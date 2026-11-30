from app import create_app

app = create_app()

if __name__ == "__main__":
    from app.services.release_checks import production_mode
    if production_mode():
        raise RuntimeError("Use a production WSGI server instead of python app.py.")
    app.run(debug=True)