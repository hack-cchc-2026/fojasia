"""Launch the local Mis propiedades demo with the FIA-052 scheduler."""

from followup.demo import main

from .views import mount_properties_page


if __name__ == "__main__":
    main(configure=mount_properties_page, page="/mis-propiedades")
