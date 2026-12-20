from flask import Flask
from flask_cors import CORS


def create_app():
    app = Flask(__name__)
    CORS(app)

    from controllers.usage import usage
    app.register_blueprint(usage)

    return app


app = create_app()

if __name__ == '__main__':
    app.run(port=5000)