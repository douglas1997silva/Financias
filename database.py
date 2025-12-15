from flask_sqlalchemy import SQLAlchemy
import os

# Configuração do banco de dados
basedir = os.path.abspath(os.path.dirname(__file__))
database_path = os.path.join(basedir, 'controle_financeiro.db')

db = SQLAlchemy()

def init_app(app):
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{database_path}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)