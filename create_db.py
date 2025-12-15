from app import app, db
from models import Transacao

def criar_banco():
    with app.app_context():
        # Criar todas as tabelas
        db.create_all()
        print("✅ Banco de dados criado com sucesso!")
        print("📊 Tabela 'Transacao' criada")
        
        # Verificar se existem transações
        total_transacoes = Transacao.query.count()
        print(f"📈 Total de transações no banco: {total_transacoes}")

if __name__ == '__main__':
    criar_banco()