from database import db
from datetime import datetime

class Transacao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    valor = db.Column(db.Float, nullable=False)
    responsavel = db.Column(db.String(50), nullable=False)
    tipo = db.Column(db.String(10), nullable=False)
    sub_categoria = db.Column(db.String(50), nullable=False)
    conta = db.Column(db.String(50), nullable=False)
    descricao = db.Column(db.String(150), nullable=True)
    comprovante_path = db.Column(db.String(500), nullable=True)  # Aumentado para caminhos mais longos
    data_registro = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'valor': self.valor,
            'responsavel': self.responsavel,
            'tipo': self.tipo,
            'sub_categoria': self.sub_categoria,
            'conta': self.conta,
            'descricao': self.descricao,
            'comprovante_path': self.comprovante_path,
            'comprovante_filename': self.comprovante_path.split('/')[-1] if self.comprovante_path else None,
            'data_registro': self.data_registro.strftime('%Y-%m-%d %H:%M:%S')
        }

    def __repr__(self):
        return f"Transacao('{self.valor}', '{self.sub_categoria}', '{self.responsavel}')"