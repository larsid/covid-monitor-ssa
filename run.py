from wsgiref.simple_server import make_server

from covid_client import create_app


def main() -> None:
    app = create_app()
    with make_server("127.0.0.1", 5000, app) as server:
        print("Serving on http://127.0.0.1:5000")
        server.serve_forever()


if __name__ == "__main__":
    main()
