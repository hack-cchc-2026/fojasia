"""FIA-054 read-only workflows, shared by every calling scenario."""

import asyncio
from base64 import b64decode, b64encode
from dataclasses import dataclass
from datetime import UTC, datetime
from html import escape
from pathlib import Path
import re
from typing import Annotated, Awaitable, Callable, Literal
from urllib.parse import urlsplit

from playwright.async_api import (
    Error as BrowserError,
    FrameLocator,
    Locator,
    Page,
    Route,
    TimeoutError as BrowserTimeout,
    async_playwright,
)
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Mode = Literal["fixture", "live"]
Progress = Callable[[str, str | None], Awaitable[None]]
Certificate = Callable[[bytes], None]
MAX_CERTIFICATE_BYTES = 512 * 1024
Status = Literal["ok", "not_found", "manual_required", "source_unavailable", "layout_changed"]
TgrReviewReason = Literal["access_verification", "request_denied", "awaiting_search"]
Positive = Annotated[int, Field(strict=True, gt=0, le=999_999)]
Commune = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=3, max_length=80,
                      pattern=r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ .'-]+$"),
]
PDF_FRAME = 'iframe[src*="CertDeudasRolCutAixWeb"]'
CHALLENGE = 'iframe[title*="recaptcha challenge" i], iframe[src*="/recaptcha/api2/bframe"]'
TGR_ACCESS_CHECK = re.compile(r"verify that you['’]re not a robot", re.IGNORECASE)
TGR_DENIED = re.compile(r"\bla solicitud fue denegada por controles de seguridad\b")
SII_HOST = "www2.sii.cl"
SII_SIMPLE_PDF_URL = f"https://{SII_HOST}/app/vicana/v1/cert-avaluo-fiscal/obtener/simple"
CBR_HOST = "www.cbrbuin.cl"
TGR_HOST = "tgr.gob.cl"
STEP_PAUSE_SECONDS = 1
ACTION_TIMEOUT_MS = 14_000
OUTCOME_TIMEOUT_MS = 24_000
LOOKUP_TIMEOUT_SECONDS = 65
FIXTURES = Path(__file__).with_name("fixtures")


@dataclass(frozen=True)
class Preview:
    institution: str
    heading: str
    controls: tuple[tuple[str, str], ...]
    frame: str | None = None


SII_PREVIEW = Preview("Servicio de Impuestos Internos", "Consulta de avalúo fiscal",
                      (("Comuna", "#comunaR"), ("Manzana", "#rolR"), ("Predio", "#nroR")))
TGR_PREVIEW = Preview("Tesorería General de la República", "Certificado de deuda de contribuciones",
                      (("Región", "#region"), ("Comuna", "#comuna"), ("Rol", "#rol"), ("Subrol", "#subRol")),
                      frame=PDF_FRAME)
CBR_PREVIEW = Preview("Conservador de Bienes Raíces de Buin", "Índices y Planos",
                      (("Foja", "#foja-tab-pane input[name=foja]"), ("Número", "#foja-tab-pane input[name=numero]"),
                       ("Año", "#foja-tab-pane input[name=anho]")))


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SiiForm(Form):
    commune: Commune
    block: Positive
    lot: Positive


class SiiCertificateUse(Form):
    institution: Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=160)]
    reason: Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=300)]


class SiiCertificateForm(SiiForm):
    certificate_use: SiiCertificateUse | None = None
    view_only: Annotated[bool, Field(strict=True)] = False


class CbrForm(Form):
    foja: Positive
    number: Positive
    year: Annotated[int, Field(strict=True, ge=1857, le=2100)]


class TgrForm(SiiForm):
    region: Annotated[int, Field(strict=True, ge=1, le=16)]
    prepare_only: Annotated[bool, Field(strict=True)] = False


class Result(Form):
    institution: str
    operation: str
    flow_version: str
    mode: Mode
    status: Status
    source_url: str
    observed_at: datetime
    amount_clp: int | None = None
    period: str | None = None
    certificate_available: bool | None = None
    certificate_email_offered: bool | None = None
    review_reason: TgrReviewReason | None = None


class LookupStopped(Exception):
    def __init__(self, status: Status, review_reason: TgrReviewReason | None = None):
        self.status = status
        self.review_reason = review_reason


def compact(text: str) -> str:
    return " ".join(text.split()).casefold()


def numbers(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"[0-9]+", text))


async def visible(locator: Locator) -> bool:
    return bool(await locator.evaluate_all(
        "(nodes) => nodes.some(node => node.checkVisibility())"
    ))


async def wait_for_outcome(checks: Callable[[], Awaitable[dict | None]]) -> dict:
    deadline = asyncio.get_running_loop().time() + OUTCOME_TIMEOUT_MS / 1000
    while asyncio.get_running_loop().time() < deadline:
        outcome = await checks()
        if outcome is not None:
            return outcome
        await asyncio.sleep(0.2)
    raise LookupStopped("layout_changed")


def validated_sii_pdf(payload: bytes) -> bytes | None:
    if (len(payload) <= MAX_CERTIFICATE_BYTES and payload.startswith(b"%PDF-")
            and payload.rstrip().endswith(b"%%EOF")):
        return payload
    return None


async def view_sii_pdf(page: Page, action: Locator) -> bytes | None:
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    if await visible(page.locator(CHALLENGE)):
        return None
    async with page.expect_response(lambda response: (
        response.url == SII_SIMPLE_PDF_URL and response.request.method == "POST"
        and response.request.frame == page.main_frame
    ), timeout=6_000) as event:
        await action.click(timeout=2_500)
    response = await event.value
    if not response.ok or await visible(page.locator(CHALLENGE)):
        return None
    async with asyncio.timeout(6):
        payload = await response.body()
    if payload.startswith(b"%PDF-"):
        return validated_sii_pdf(payload)
    if len(payload) <= 4 * ((MAX_CERTIFICATE_BYTES + 2) // 3) + 2:
        return validated_sii_pdf(b64decode(payload.strip(), validate=True))
    return None


async def get_sii_certificate(page: Page, table: Locator, row: Locator,
                              certificate_use: SiiCertificateUse | None = None,
                              *, view_only: bool = False) -> bytes | None:
    control = row.locator('input[type="checkbox"]')
    verb = "ver" if view_only else "descargar"
    action = page.get_by_role(
        "button", name=re.compile(rf"^{verb} certificado(?:\s*\/\s*antecedentes)?$", re.I),
    ).filter(visible=True)
    selected = table.locator('tbody input[type="checkbox"]:checked')
    downloaded_from_dialog = False

    async def download_from(button: Locator):
        await asyncio.sleep(STEP_PAUSE_SECONDS)
        async with page.expect_download(timeout=6_000) as event:
            await button.click(timeout=2_500)
        return await event.value

    try:
        if (await control.count() != 1 or await action.count() != 1
                or await visible(page.locator(CHALLENGE))):
            return None
        if await selected.count() != int(await control.is_checked()):
            return None
        if not await control.is_checked():
            marker = row.locator(".checkmark").filter(visible=True)
            if await marker.count() == 0:
                marker = row.locator(".easy-checkbox").filter(visible=True)
            trigger = marker if await marker.count() == 1 else control
            await asyncio.sleep(STEP_PAUSE_SECONDS)
            await trigger.click(timeout=2_500)
        if not await control.is_checked() or await selected.count() != 1:
            return None
        if view_only:
            return await view_sii_pdf(page, action)
        try:
            document = await download_from(action)
        except BrowserTimeout:
            dialog = page.get_by_role("dialog").filter(visible=True)
            confirm = dialog.get_by_role("button", name="DESCARGAR", exact=True)
            if certificate_use is None or not await visible(confirm) or await visible(page.locator(CHALLENGE)):
                return None
            institution = dialog.locator("select#tipoInstitucionD")
            reason = dialog.locator("textarea#MotivoTxtD")
            if not await visible(institution) or not await visible(reason):
                return None
            options = await institution.locator("option:enabled").evaluate_all(
                "nodes => nodes.map(node => [node.label, node.value])"
            )
            matches = [value for label, value in options
                       if value and compact(label) == compact(certificate_use.institution)]
            if len(matches) != 1:
                return None
            await asyncio.sleep(STEP_PAUSE_SECONDS)
            await institution.select_option(value=matches[0], timeout=2_500)
            await asyncio.sleep(STEP_PAUSE_SECONDS)
            await reason.fill(certificate_use.reason, timeout=2_500)
            if await visible(page.locator(CHALLENGE)):
                return None
            document = await download_from(confirm)
            downloaded_from_dialog = True
        address = document.url.removeprefix("blob:")
        if address.startswith("data:"):
            origin = urlsplit(document.page.url)
            media_type = address.split(",", 1)[0]
            if (not downloaded_from_dialog or document.page != page
                    or (origin.scheme, origin.hostname) != ("https", SII_HOST) or origin.port not in (None, 443)
                    or media_type not in {"data:application/pdf;base64", "data:application/octet-stream;base64"}
                    or not document.suggested_filename.lower().endswith(".pdf")):
                return None
        else:
            url = urlsplit(address)
            if (url.scheme, url.hostname) != ("https", SII_HOST) or url.port not in (None, 443):
                return None
        async with asyncio.timeout(6):
            path = await document.path()
        with path.open("rb") as file:
            payload = file.read(MAX_CERTIFICATE_BYTES + 1)
        return validated_sii_pdf(payload)
    except (BrowserError, OSError, TimeoutError, ValueError):
        pass
    return None


async def read_sii(page: Page, form: SiiForm, progress: Progress | None = None,
                   receive_certificate: Certificate | None = None) -> dict:
    close = page.get_by_text("CERRAR", exact=True)
    await page.locator("#comunaR").wait_for(state="visible")
    if await visible(close):
        await asyncio.sleep(STEP_PAUSE_SECONDS)
        await close.first.click()
    if progress:
        await progress("form", await portal_preview(page, "form", SII_PREVIEW))

    commune = page.locator("#comunaR")
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await commune.fill("")
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await commune.press_sequentially(form.commune[:3].upper(), delay=100)
    choices = page.get_by_text(form.commune.upper(), exact=True)
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await choices.filter(visible=True).first.click()
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await page.locator("#rolR").fill(str(form.block))
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await page.locator("#nroR").fill(str(form.lot))

    certificate = page.get_by_role("row").filter(
        has=page.get_by_text("Certificado de Avalúo Fiscal Simple", exact=True)
    )
    control = certificate.locator('input[type="checkbox"]')
    await control.wait_for(state="attached")
    if not await control.is_checked():
        await asyncio.sleep(STEP_PAUSE_SECONDS)
        await certificate.locator(".easy-checkbox").click()
    if not await control.is_checked():
        raise LookupStopped("layout_changed")
    if receive_certificate and await certificate.locator("xpath=ancestor::table[1]").locator(
        'input[type="checkbox"]:checked'
    ).count() != 1:
        receive_certificate = None

    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await page.locator("button#Rol").filter(visible=True).click()
    if progress:
        await progress("waiting", None)

    async def result() -> dict | None:
        if await visible(page.locator(CHALLENGE)):
            raise LookupStopped("manual_required")
        table = page.get_by_role("table").filter(has_text="Avalúo fiscal vigente")
        if await visible(page.get_by_text(
            re.compile(r"^(No se (encontraron|han encontrado) (registros|resultados)|"
                       r"No hay datos disponibles en la tabla)\.?$", re.I)
        )):
            raise LookupStopped("not_found")
        matches = []
        for current in await table.all():
            for row in await current.locator("tbody tr:visible").all():
                cells = await row.locator("td").all_inner_texts()
                for index, cell in enumerate(cells):
                    if (compact(cell) == compact(form.commune) and index + 4 < len(cells)
                            and numbers(cells[index + 1]) == (form.block, form.lot)):
                        amount = cells[index + 4].strip()
                        if not re.fullmatch(r"\$?\s*(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)", amount):
                            raise LookupStopped("layout_changed")
                        # The published listing does not identify a fiscal period.
                        observation = {"amount_clp": int(re.sub(r"[^0-9]", "", amount))}
                        if receive_certificate is None:
                            return observation
                        matches.append((current, row, observation))
        if matches:
            result_table, row, observation = matches[0]
            if len(matches) == 1:
                use = form.certificate_use if isinstance(form, SiiCertificateForm) else None
                view_only = isinstance(form, SiiCertificateForm) and form.view_only
                document = await get_sii_certificate(page, result_table, row, use, view_only=view_only)
                if document:
                    receive_certificate(document)
            return observation
        return None

    return await wait_for_outcome(result)


async def read_cbr(page: Page, form: CbrForm, progress: Progress | None = None) -> dict:
    panel = page.locator("#foja-tab-pane")
    if not await visible(panel):
        await asyncio.sleep(STEP_PAUSE_SECONDS)
        await page.get_by_role("tab", name=re.compile("foja", re.I)).click()
    if progress:
        await progress("form", await portal_preview(page, "form", CBR_PREVIEW))
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await panel.locator('input[name="foja"], input[id="foja"]').fill(str(form.foja))
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await panel.locator('input[name="numero"], input[id="numero"]').fill(str(form.number))
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await panel.locator('input[name="anho"], input[id="anho"]').fill(str(form.year))
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    if await visible(panel.locator(
        '.g-recaptcha, iframe[title*="reCAPTCHA" i], [aria-label="reCAPTCHA"]'
    )) or await panel.locator("[data-sitekey]").count() or await visible(page.locator(CHALLENGE)):
        raise LookupStopped("manual_required")
    await panel.get_by_role("button", name="Buscar", exact=True).click()
    if progress:
        await progress("waiting", None)

    async def result() -> dict | None:
        if await visible(page.locator(CHALLENGE)):
            raise LookupStopped("manual_required")
        if await visible(page.get_by_text(re.compile(
            r"^(Sin coincidencias|No se encontraron (registros|resultados))\.?$", re.I
        ))):
            raise LookupStopped("not_found")
        for table in await page.get_by_role("table").all():
            headers = [compact(cell) for cell in await table.locator("thead th").all_inner_texts()]
            if not {"foja", "número", "año"} <= set(headers):
                continue
            indices = [headers.index(label) for label in ("foja", "número", "año")]
            for row in await table.locator("tbody tr:visible").all():
                cells = await row.locator("td").all_inner_texts()
                if len(cells) > max(indices) and all(
                    numbers(cells[index]) == (expected,)
                    for index, expected in zip(indices, (form.foja, form.number, form.year))
                ):
                    return {}
        return None

    return await wait_for_outcome(result)


async def portal_preview(page: Page, stage: str, preview: Preview) -> str | None:
    """Render verified public elements in an isolated page, without portal HTML or field values."""
    try:
        async with asyncio.timeout(2):
            heading = preview.heading
            if stage == "portal":
                if not await visible(page.get_by_role("heading", name=heading, exact=True)):
                    return None
                controls = ""
            else:
                form = page.frame_locator(preview.frame) if preview.frame else page
                for _, selector in preview.controls:
                    if not await visible(form.locator(selector)):
                        return None
                controls = "<dl>" + "".join(f"<dt>{escape(label)}</dt><dd>••••</dd>" for label, _ in preview.controls) + "</dl>"
            browser = page.context.browser
            if browser is None:
                return None
            isolated = await browser.new_context(viewport={"width": 460, "height": 222},
                                                 device_scale_factor=2, java_script_enabled=False)
            try:
                view = await isolated.new_page()
                await view.set_content(f'''<!doctype html><html lang="es"><meta charset="utf-8">
                <style>body{{margin:0;background:#fff;color:#142640;font:15px Arial}}
                header{{background:#12365a;color:#fff;padding:11px 18px;font-weight:bold}}
                main{{padding:14px 18px}}h1{{font-size:20px;margin:0 0 12px}}
                dl{{display:grid;grid-template-columns:7rem 1fr;gap:6px 12px;margin:0}}
                dd{{margin:0;padding:3px 8px;background:#eff3f7;border-radius:4px}}</style>
                <header>{escape(preview.institution)}</header>
                <main><h1>{escape(heading)}</h1>{controls}</main></html>''')
                png = await view.screenshot(type="png", timeout=850)
                return b64encode(png).decode() if len(png) <= 48 * 1024 else None
            finally:
                await isolated.close()
    except (BrowserError, TimeoutError):
        return None


async def check_tgr_access(source: Page | FrameLocator) -> None:
    rendered = await source.locator("body").evaluate_all("(nodes) => nodes.map(node => node.innerText)")
    if any(TGR_DENIED.search(compact(text)) for text in rendered):
        raise LookupStopped("manual_required", "request_denied")
    if await visible(source.locator(CHALLENGE)):
        raise LookupStopped("manual_required", "access_verification")


async def read_tgr(page: Page, form: TgrForm, progress: Progress | None = None,
                   receive_certificate: Certificate | None = None) -> dict:
    frame = page.frame_locator(PDF_FRAME)
    await check_tgr_access(page)
    await frame.locator("#region").wait_for(state="visible")
    await check_tgr_access(frame)
    if progress:
        await progress("form", await portal_preview(page, "form", TGR_PREVIEW))
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await frame.locator("#region").select_option(value=str(form.region))
    commune_format = re.compile(rf"^\s*{re.escape(form.commune)}\s*\([0-9]+\)\s*$", re.I)
    options = frame.locator("#comuna option").filter(has_text=commune_format)
    await options.first.wait_for(state="attached")
    values = await options.evaluate_all("(nodes) => nodes.map(node => node.value)")
    if len(values) != 1:
        raise LookupStopped("layout_changed")
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await frame.locator("#comuna").select_option(value=values[0])
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await frame.locator("#rol").fill(str(form.block))
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await frame.locator("#subRol").fill(str(form.lot))
    await asyncio.sleep(STEP_PAUSE_SECONDS)
    await check_tgr_access(page)
    await check_tgr_access(frame)
    if form.prepare_only:
        raise LookupStopped("manual_required", "awaiting_search")
    await frame.locator("#buscar").click()
    if progress:
        await progress("waiting", None)

    async def result() -> dict | None:
        await check_tgr_access(page)
        await check_tgr_access(frame)
        certificate = await frame.locator("iframe, object, embed").evaluate_all(
            """(nodes, limit) => {
                const prefix = 'data:application/pdf;base64,';
                const values = nodes.map(node => node.getAttribute('src') || node.getAttribute('data') || '');
                const pdf = values.find(value => value.startsWith(prefix + 'JVBERi0'));
                if (!pdf) return false;
                return limit && pdf.length - prefix.length <= limit ? pdf.slice(prefix.length) : true;
            }""", 4 * ((MAX_CERTIFICATE_BYTES + 2) // 3) if receive_certificate else 0,
        )
        if isinstance(certificate, str) and receive_certificate:
            try:
                payload = b64decode(certificate, validate=True)
            except ValueError:
                payload = b""
            certificate = (len(payload) <= MAX_CERTIFICATE_BYTES and payload.startswith(b"%PDF-")
                           and payload.rstrip().endswith(b"%%EOF"))
            if certificate:
                receive_certificate(payload)
        email_offered = (
            await visible(frame.get_by_text(re.compile(r"^Para recibir copia de este certificado por e-?mail\b", re.I)))
            and await visible(frame.locator('input[type="email"], input[placeholder*="mail de destino" i]'))
            and await visible(frame.get_by_role("button", name=re.compile(r"^enviar$", re.I)))
        )
        if not certificate and email_offered:
            viewers = frame.locator('object[type="application/pdf"][data], embed[type="application/pdf"][src]')
            certificate = await viewers.evaluate_all(
                """nodes => nodes.some(node => {
                    const address = node.getAttribute('data') || node.getAttribute('src') || '';
                    return node.checkVisibility() && address.startsWith('blob:' + new URL(node.baseURI).origin + '/');
                })""",
            )
        if certificate:
            return {"certificate_available": True, "certificate_email_offered": email_offered}
        if await visible(frame.get_by_text(re.compile(
            r"^(No se encontr[óo] (el rol|la propiedad)|No se encontraron resultados)\.?$", re.I
        ))):
            raise LookupStopped("not_found")
        return None

    return await wait_for_outcome(result)


@dataclass(frozen=True)
class Flow:
    model: type[Form]
    read: Callable[..., Awaitable[dict]]
    url: str
    fixture: str
    navigation_hosts: frozenset[str]
    version: str = "1"
    preview: Preview | None = None


CATALOG = {
    ("sii", "assessment"): Flow(
        SiiForm, read_sii, f"https://{SII_HOST}/vicana/Menu/ConsultarAntecedentesSC",
        "sii.html", frozenset({SII_HOST}), version="4", preview=SII_PREVIEW,
    ),
    ("cbr-buin", "property-index"): Flow(
        CbrForm, read_cbr, f"https://{CBR_HOST}/solicitudes/indices/indices_propiedad.php",
        "cbr.html", frozenset({CBR_HOST}), preview=CBR_PREVIEW,
    ),
    ("tgr", "contribution-debt"): Flow(
        TgrForm, read_tgr, f"https://{TGR_HOST}/tramites-tgr/certificado-de-deuda-de-contribuciones/",
        "tgr.html", frozenset({TGR_HOST, "www.tesoreria.cl"}), version="4", preview=TGR_PREVIEW,
    ),
}


async def intercept(route: Route, flow: Flow, mode: Mode) -> None:
    url = urlsplit(route.request.url)
    if mode == "fixture":
        body = flow.fixture if route.request.url == flow.url else None
        if flow.read is read_tgr and route.request.url == "https://www.tesoreria.cl/CertDeudasRolCutAixWeb":
            body = "tgr-form.html"
        if (flow.read is read_sii and route.request.url == SII_SIMPLE_PDF_URL
                and route.request.method == "POST"):
            if route.request.post_data == "lot=42":
                await route.fulfill(path=FIXTURES / "sii-simple-pdf.b64", content_type="application/json")
            else:
                await route.fulfill(body=b64encode(b"Fixture without a PDF").decode(), content_type="application/json")
        elif body is not None:
            await route.fulfill(path=FIXTURES / body, content_type="text/html; charset=utf-8")
        else:
            await route.abort()
        return

    challenge_resource = (flow.read is read_cbr and not route.request.is_navigation_request()
                          and route.request.method in {"GET", "HEAD"}
                          and url.hostname in {"www.google.com", "www.recaptcha.net"}
                          and url.path.startswith("/recaptcha/"))
    if (url.scheme != "https" or url.port not in (None, 443)
            or (url.hostname not in flow.navigation_hosts and not challenge_resource)):
        await route.abort()
    else:
        await route.continue_()


async def lookup(key: tuple[str, str], form: Form, mode: Mode, *, sandbox_fixture: bool = False,
                 progress: Progress | None = None, receive_certificate: Certificate | None = None) -> Result:
    flow = CATALOG[key]
    status: Status = "source_unavailable"
    review_reason = None
    data = {}
    try:
        async with asyncio.timeout(LOOKUP_TIMEOUT_SECONDS):
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(
                    chromium_sandbox=mode == "live" or sandbox_fixture, args=["--disable-extensions"]
                )
                try:
                    context = await browser.new_context(
                        accept_downloads=flow.read is read_sii and receive_certificate is not None,
                        service_workers="block",
                    )

                    async def handle(route: Route) -> None:
                        await intercept(route, flow, mode)

                    await context.route("**/*", handle)
                    page = await context.new_page()
                    page.set_default_timeout(ACTION_TIMEOUT_MS)
                    response = await page.goto(flow.url, wait_until="domcontentloaded")
                    final_url = urlsplit(page.url)
                    if (not response or not response.ok or final_url.scheme != "https"
                            or final_url.hostname not in flow.navigation_hosts):
                        raise LookupStopped("source_unavailable")
                    if flow.read is read_tgr and response.status == 202:
                        messages = await page.locator("noscript").all_text_contents()
                        if any(TGR_ACCESS_CHECK.search(message) for message in messages):
                            raise LookupStopped("manual_required", "access_verification")
                    try:
                        if progress and flow.preview:
                            expected_url = urlsplit(flow.url)
                            expected_page = (final_url.hostname, final_url.path.rstrip("/")) == (
                                expected_url.hostname, expected_url.path.rstrip("/"),
                            )
                            preview = await portal_preview(page, "portal", flow.preview) if expected_page else None
                            await progress("portal", preview)
                            data = (await flow.read(page, form, progress, receive_certificate)
                                    if flow.read in (read_tgr, read_sii) else await flow.read(page, form, progress))
                        else:
                            data = await flow.read(page, form)
                    except BrowserTimeout as exc:
                        raise LookupStopped("layout_changed") from exc
                    status = "ok"
                finally:
                    await browser.close()
    except LookupStopped as exc:
        status = exc.status
        review_reason = exc.review_reason
    except (BrowserError, TimeoutError):
        # Playwright errors may contain the submitted fields.
        status = "source_unavailable"
    return Result(
        institution=key[0], operation=key[1], flow_version=flow.version,
        source_url=flow.url, mode=mode, status=status, observed_at=datetime.now(UTC),
        review_reason=review_reason,
        **(data if status == "ok" else {}),
    )
