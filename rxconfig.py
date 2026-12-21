"""Configuración de la aplicación Reflex para Control Normativo Energético."""

import reflex as rx

config = rx.Config(
    app_name="normativo_web",
    plugins=[
        rx.plugins.TailwindV4Plugin(),
    ],
)
