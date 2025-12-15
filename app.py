from flask import Flask
from database import db, init_app

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = 'sua_chave_secreta_super_segura_aqui_2024'
    
    # Inicializar database
    init_app(app)
    
    # Importar e inicializar rotas DEPOIS de criar o app
    from routes import init_routes
    init_routes(app)
    
    return app

app = create_app()

if __name__ == '__main__':
    print("🚀 Iniciando Controle Financeiro Familiar...")
    print("📊 Acesse: http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)