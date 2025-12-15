from flask import render_template, request, jsonify, send_file
from database import db
from models import Transacao
from sqlalchemy import func
from datetime import datetime
import io
import csv
import json
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from werkzeug.utils import secure_filename

# Configurações de E-mail (configure com seus dados)
EMAIL_CONFIG = {
    'smtp_server': 'smtp.gmail.com',
    'smtp_port': 587,
    'sender_email': 'douglas.olliveira1997@gmail.com',
    'sender_password': 'yguu wnuu ghdd xjte'  # Use senha de app do Gmail
}

# Configurações de Upload
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'txt'}
MAX_FILE_SIZE = 16 * 1024 * 1024  # 16MB

def init_routes(app):
    
    # Configurar pasta de uploads
    app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
    app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE
    
    # Criar pasta de uploads se não existir
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)

    def allowed_file(filename):
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

    def send_email_with_attachment(to_email, subject, message, attachment_path=None):
        try:
            # Criar mensagem
            msg = MIMEMultipart()
            msg['From'] = EMAIL_CONFIG['sender_email']
            msg['To'] = to_email
            msg['Subject'] = subject

            # Adicionar corpo do e-mail
            msg.attach(MIMEText(message, 'plain'))

            # Adicionar anexo se fornecido
            if attachment_path and os.path.exists(attachment_path):
                with open(attachment_path, 'rb') as attachment:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(attachment.read())
                
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename= {os.path.basename(attachment_path)}'
                )
                msg.attach(part)

            # Conectar ao servidor SMTP e enviar
            server = smtplib.SMTP(EMAIL_CONFIG['smtp_server'], EMAIL_CONFIG['smtp_port'])
            server.starttls()
            server.login(EMAIL_CONFIG['sender_email'], EMAIL_CONFIG['sender_password'])
            text = msg.as_string()
            server.sendmail(EMAIL_CONFIG['sender_email'], to_email, text)
            server.quit()
            
            return True, "E-mail enviado com sucesso!"
            
        except Exception as e:
            return False, f"Erro ao enviar e-mail: {str(e)}"

    @app.route("/")
    def index():
        return render_template('index.html')

    @app.route("/api/transacoes", methods=['GET'])
    def get_transacoes():
        try:
            # Obter parâmetros de filtro
            date_from = request.args.get('date_from')
            date_to = request.args.get('date_to')
            
            query = Transacao.query
            
            # Aplicar filtros de data se fornecidos
            if date_from:
                date_from = datetime.strptime(date_from, '%Y-%m-%d')
                query = query.filter(Transacao.data_registro >= date_from)
            
            if date_to:
                date_to = datetime.strptime(date_to, '%Y-%m-%d')
                query = query.filter(Transacao.data_registro <= date_to)
            
            transacoes = query.order_by(Transacao.data_registro.desc()).all()
            return jsonify([transacao.to_dict() for transacao in transacoes])
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @app.route("/api/resumo", methods=['GET'])
    def get_resumo():
        try:
            # Obter parâmetros de filtro
            date_from = request.args.get('date_from')
            date_to = request.args.get('date_to')
            
            # Query base
            query = db.session.query(Transacao)
            
            # Aplicar filtros de data se fornecidos
            if date_from:
                date_from = datetime.strptime(date_from, '%Y-%m-%d')
                query = query.filter(Transacao.data_registro >= date_from)
            
            if date_to:
                date_to = datetime.strptime(date_to, '%Y-%m-%d')
                query = query.filter(Transacao.data_registro <= date_to)
            
            # Saldo total
            saldo_total = query.with_entities(func.sum(Transacao.valor)).scalar() or 0
            
            # Saldo por conta
            saldos_conta = query.with_entities(
                Transacao.conta,
                func.sum(Transacao.valor).label('saldo')
            ).group_by(Transacao.conta).all()
            
            saldo_por_conta = {conta: saldo for conta, saldo in saldos_conta}
            
            # Total por categoria
            categorias = query.with_entities(
                Transacao.sub_categoria,
                func.sum(Transacao.valor).label('total')
            ).group_by(Transacao.sub_categoria).all()
            
            total_por_categoria = {categoria: total for categoria, total in categorias}
            
            return jsonify({
                'saldo_total': saldo_total,
                'saldo_por_conta': saldo_por_conta,
                'total_por_categoria': total_por_categoria
            })
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @app.route("/api/transacoes", methods=['POST'])
    def add_transacao():
        try:
            data = request.get_json()
            
            valor_original = float(data['valor'])
            tipo = data['tipo']
            data_transacao = datetime.strptime(data.get('data', datetime.now().strftime('%Y-%m-%d')), '%Y-%m-%d')
            
            # Converte para negativo se for despesa
            valor_final = valor_original if tipo == 'Receita' else -valor_original
            
            nova_transacao = Transacao(
                valor=valor_final,
                tipo=tipo,
                responsavel=data['responsavel'],
                sub_categoria=data['sub_categoria'],
                conta=data['conta'],
                descricao=data.get('descricao', ''),
                comprovante_path=data.get('comprovante_path', ''),
                data_registro=data_transacao
            )
            
            db.session.add(nova_transacao)
            db.session.commit()
            
            return jsonify({'message': 'Transação adicionada com sucesso!', 'transacao': nova_transacao.to_dict()})
            
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 500

    @app.route("/api/transacoes/upload", methods=['POST'])
    def upload_comprovante():
        try:
            if 'file' not in request.files:
                return jsonify({'error': 'Nenhum arquivo enviado'}), 400
            
            file = request.files['file']
            transacao_id = request.form.get('transacao_id')
            
            if file.filename == '':
                return jsonify({'error': 'Nenhum arquivo selecionado'}), 400
            
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                # Adicionar timestamp para evitar conflitos de nome
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"{timestamp}_{filename}"
                
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                
                # Se uma transacao_id foi fornecida, atualizar o comprovante_path
                if transacao_id:
                    transacao = Transacao.query.get(transacao_id)
                    if transacao:
                        transacao.comprovante_path = filepath
                        db.session.commit()
                
                return jsonify({
                    'message': 'Arquivo enviado com sucesso!',
                    'filename': filename,
                    'filepath': filepath
                })
            else:
                return jsonify({'error': 'Tipo de arquivo não permitido'}), 400
                
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @app.route("/api/transacoes/<int:id>", methods=['DELETE'])
    def delete_transacao(id):
        try:
            transacao = Transacao.query.get_or_404(id)
            
            # Remover arquivo de comprovante se existir
            if transacao.comprovante_path and os.path.exists(transacao.comprovante_path):
                os.remove(transacao.comprovante_path)
            
            db.session.delete(transacao)
            db.session.commit()
            return jsonify({'message': 'Transação deletada com sucesso!'})
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': str(e)}), 500

    @app.route("/api/export/csv")
    def export_csv():
        try:
            # Obter parâmetros de filtro
            date_from = request.args.get('date_from')
            date_to = request.args.get('date_to')
            
            query = Transacao.query
            
            # Aplicar filtros de data se fornecidos
            if date_from:
                date_from = datetime.strptime(date_from, '%Y-%m-%d')
                query = query.filter(Transacao.data_registro >= date_from)
            
            if date_to:
                date_to = datetime.strptime(date_to, '%Y-%m-%d')
                query = query.filter(Transacao.data_registro <= date_to)
            
            # Criar CSV
            buffer = io.StringIO()
            writer = csv.writer(buffer, delimiter=';')
            
            # Cabeçalho
            writer.writerow(['Data', 'Descrição', 'Categoria', 'Tipo', 'Valor (R$)', 'Responsável', 'Conta', 'Comprovante'])
            
            # Dados
            transacoes = query.order_by(Transacao.data_registro.desc()).all()
            
            for transacao in transacoes:
                writer.writerow([
                    transacao.data_registro.strftime('%d/%m/%Y'),
                    transacao.descricao or transacao.sub_categoria,
                    transacao.sub_categoria,
                    transacao.tipo,
                    f"{transacao.valor:.2f}",
                    transacao.responsavel,
                    transacao.conta,
                    'Sim' if transacao.comprovante_path else 'Não'
                ])
            
            buffer.seek(0)
            output = io.BytesIO()
            output.write(buffer.getvalue().encode('utf-8-sig'))
            output.seek(0)
            
            return send_file(
                output,
                as_attachment=True,
                download_name=f'relatorio_financeiro_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv',
                mimetype='text/csv'
            )
            
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @app.route("/api/send-email", methods=['POST'])
    def send_email_report():
        try:
            data = request.get_json()
            
            to_email = data.get('to')
            subject = data.get('subject', 'Relatório Financeiro - FinanceFlow')
            message = data.get('message', 'Segue em anexo o relatório financeiro solicitado.')
            
            if not to_email:
                return jsonify({'error': 'E-mail destinatário é obrigatório'}), 400

            # Gerar relatório temporário
            date_from = data.get('date_from')
            date_to = data.get('date_to')
            
            query = Transacao.query
            
            if date_from:
                date_from = datetime.strptime(date_from, '%Y-%m-%d')
                query = query.filter(Transacao.data_registro >= date_from)
            
            if date_to:
                date_to = datetime.strptime(date_to, '%Y-%m-%d')
                query = query.filter(Transacao.data_registro <= date_to)
            
            # Criar arquivo CSV temporário
            temp_filename = f"relatorio_temp_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            temp_filepath = os.path.join(app.config['UPLOAD_FOLDER'], temp_filename)
            
            with open(temp_filepath, 'w', newline='', encoding='utf-8-sig') as csvfile:
                writer = csv.writer(csvfile, delimiter=';')
                writer.writerow(['Data', 'Descrição', 'Categoria', 'Tipo', 'Valor (R$)', 'Responsável', 'Conta'])
                
                transacoes = query.order_by(Transacao.data_registro.desc()).all()
                for transacao in transacoes:
                    writer.writerow([
                        transacao.data_registro.strftime('%d/%m/%Y'),
                        transacao.descricao or transacao.sub_categoria,
                        transacao.sub_categoria,
                        transacao.tipo,
                        f"{transacao.valor:.2f}",
                        transacao.responsavel,
                        transacao.conta
                    ])

            # Enviar e-mail com anexo
            success, result_message = send_email_with_attachment(
                to_email=to_email,
                subject=subject,
                message=message,
                attachment_path=temp_filepath
            )

            # Limpar arquivo temporário
            if os.path.exists(temp_filepath):
                os.remove(temp_filepath)

            if success:
                return jsonify({'message': result_message})
            else:
                return jsonify({'error': result_message}), 500
            
        except Exception as e:
            return jsonify({'error': f'Erro ao enviar e-mail: {str(e)}'}), 500

    @app.route("/api/uploads/<filename>")
    def download_file(filename):
        try:
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            if os.path.exists(filepath):
                return send_file(filepath, as_attachment=True)
            else:
                return jsonify({'error': 'Arquivo não encontrado'}), 404
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    @app.route("/api/transacoes/estatisticas")
    def get_estatisticas():
        try:
            # Obter parâmetros de filtro
            date_from = request.args.get('date_from')
            date_to = request.args.get('date_to')
            
            query = Transacao.query
            
            # Aplicar filtros de data se fornecidos
            if date_from:
                date_from = datetime.strptime(date_from, '%Y-%m-%d')
                query = query.filter(Transacao.data_registro >= date_from)
            
            if date_to:
                date_to = datetime.strptime(date_to, '%Y-%m-%d')
                query = query.filter(Transacao.data_registro <= date_to)
            
            # Estatísticas básicas
            total_transacoes = query.count()
            receitas = query.filter(Transacao.valor > 0).count()
            despesas = query.filter(Transacao.valor < 0).count()
            
            # Valor total por tipo
            total_receitas = query.filter(Transacao.valor > 0).with_entities(func.sum(Transacao.valor)).scalar() or 0
            total_despesas = query.filter(Transacao.valor < 0).with_entities(func.sum(Transacao.valor)).scalar() or 0
            
            return jsonify({
                'total_transacoes': total_transacoes,
                'receitas_count': receitas,
                'despesas_count': despesas,
                'total_receitas': total_receitas,
                'total_despesas': abs(total_despesas),
                'saldo': total_receitas + total_despesas
            })
            
        except Exception as e:
            return jsonify({'error': str(e)}), 500