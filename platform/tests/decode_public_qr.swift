import Foundation
import Vision

let screenshots = Array(CommandLine.arguments.dropFirst())
guard !screenshots.isEmpty else {
    fatalError("Indica una captura de escritorio o móvil.")
}

for path in screenshots {
    let request = VNDetectBarcodesRequest()
    request.symbologies = [.qr]
    try VNImageRequestHandler(url: URL(fileURLWithPath: path)).perform([request])
    let payloads = request.results?.compactMap { $0.payloadStringValue } ?? []
    guard payloads == ["https://fojasia.layontronic.com/"] else {
        fatalError("La captura no contiene un único QR con el destino público esperado.")
    }
    print(path + ": " + payloads[0])
}
