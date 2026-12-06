"""Punto de entrada para arrancar ReservaSalas en desarrollo."""

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Modo debug solo al ejecutar este archivo directamente (desarrollo).
    app.run(debug=True)
