"""Configuración de la aplicación Reflex para Control Normativo Energético."""

import reflex as rx

config = rx.Config(
    app_name="normativo_web",
    env_file=".env",
    plugins=[
        rx.plugins.TailwindV4Plugin(),
        rx.plugins.RadixThemesPlugin(
            theme=rx.theme(appearance="light", has_background=True, radius="large")
        ),
    ],
    disable_plugins=[rx.plugins.SitemapPlugin],
)
