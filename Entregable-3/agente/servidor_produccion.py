# -*- coding: utf-8 -*-
"""Servidor WSGI del Agente de Evidencia y Auditoria.

Por defecto solo escucha en localhost. Para publicarlo detras de un proxy HTTPS,
defina AGENTE_HOST, AGENTE_CLAVE_HASH, AGENTE_SECRETO, AGENTE_COOKIE_SEGURA=1 y
AGENTE_DETRAS_DE_PROXY=1. Nunca exponga directamente PostgreSQL, pgAdmin u Ollama.
"""

import os

from waitress import serve

from servidor_web import app, iniciar_servicios


def main():
    host = os.environ.get("AGENTE_HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = int(os.environ.get("PORT", "5000"))
    threads = max(4, int(os.environ.get("AGENTE_HILOS", "8")))
    if host not in ("127.0.0.1", "localhost", "::1") and os.environ.get("AGENTE_LOGIN", "1") == "0":
        raise SystemExit("No se permite publicar el agente sin autenticacion fuera de localhost.")
    iniciar_servicios()
    print("Agente PIMS escuchando en http://%s:%d con Waitress (%d hilos)" % (host, port, threads))
    serve(app, host=host, port=port, threads=threads, channel_timeout=300,
          clear_untrusted_proxy_headers=True)


if __name__ == "__main__":
    main()
