# -*- coding: utf-8 -*-
from flask import Blueprint, render_template, request, session, jsonify, redirect, url_for, flash, send_file
from app.utils.auth_decorators import login_required, admin_required
from app.models.wifi import WiFiUser, WiFiToken
from app.models.school import School
from app import db
import secrets
import re  # ← ADICIONAR ESTE IMPORT
from datetime import datetime, timedelta
from io import BytesIO

wifi_bp = Blueprint('wifi', __name__)

# =============================================
# ROTAS PRINCIPAIS ATUALIZADAS
# =============================================

@wifi_bp.route('/admin/wifi-users')
@login_required
@admin_required  
def users():
    """REDIRECIONAMENTO: Gestão de usuários agora é por escola"""
    return redirect(url_for('admin.schools'))

@wifi_bp.route('/wifi/tokens')
@login_required
@admin_required
def tokens():
    """Gestão de tokens"""
    tokens_list = WiFiToken.query.order_by(WiFiToken.created_at.desc()).all()
    tokens_data = []
    
    for token in tokens_list:
        tokens_data.append(token.to_dict())
    
    return render_template('gestao_tokens.html', tokens=tokens_data)


@wifi_bp.route('/admin/wifi-users/change-password/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def change_wifi_password(user_id):
    """Alterar senha do usuário WiFi - VERSÃO CORRIGIDA"""
    try:
        # Obter dados JSON da requisição
        data = request.get_json()
        if not data:
            return jsonify({
                'success': False,
                'message': 'Dados não fornecidos'
            }), 400
        
        nova_senha = data.get('nova_senha', '').strip()
        
        if not nova_senha:
            return jsonify({
                'success': False,
                'message': 'Nova senha não fornecida'
            }), 400
        
        if len(nova_senha) < 6:
            return jsonify({
                'success': False, 
                'message': 'A senha deve ter pelo menos 6 caracteres'
            }), 400
        
        # Buscar usuário
        user = WiFiUser.query.get_or_404(user_id)
        
        # Atualizar senha (em texto simples - como o FreeRADIUS espera)
        user.password = nova_senha
        user.ultimo_acesso = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Senha do usuário {user.nome_completo} alterada com sucesso!'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Erro ao alterar senha: {str(e)}'
        }), 500

# =============================================
# TROCA DE SENHA - NOVAS ROTAS
# =============================================

@wifi_bp.route('/trocar-senha-wifi', methods=['GET', 'POST'])
def trocar_senha_wifi():
    """Página para usuários WiFi trocarem sua senha"""
    
    if request.method == 'POST':
        try:
            username = request.form.get('username', '').strip()
            senha_atual = request.form.get('senha_atual', '')
            nova_senha = request.form.get('nova_senha', '')
            confirmar_senha = request.form.get('confirmar_senha', '')
            
            # Validações básicas
            if not username or not senha_atual or not nova_senha or not confirmar_senha:
                flash('Preencha todos os campos.', 'error')
                return render_template('trocar_senha_wifi.html', username=username)
            
            if nova_senha != confirmar_senha:
                flash('As senhas não coincidem.', 'error')
                return render_template('trocar_senha_wifi.html', username=username)
            
            if len(nova_senha) < 6:
                flash('A senha deve ter pelo menos 6 caracteres.', 'error')
                return render_template('trocar_senha_wifi.html', username=username)
            
            # Buscar usuário
            user = WiFiUser.query.filter_by(username=username).first()
            if not user:
                flash('Usuário não encontrado.', 'error')
                return render_template('trocar_senha_wifi.html', username=username)
            
            if not user.ativo:
                flash('Usuário inativo. Entre em contato com a administração.', 'error')
                return render_template('trocar_senha_wifi.html', username=username)
            
            # Verificar senha atual (simulação - em produção integraremos com FreeRADIUS)
            # Por enquanto, aceitamos qualquer senha atual para testes
            print(f"⚠️  SIMULAÇÃO: Usuário {username} trocando senha")
            print(f"⚠️  Senha atual fornecida: {senha_atual}")
            print(f"⚠️  Nova senha: {nova_senha}")
            
            # Atualizar senha no banco (será usada pelo FreeRADIUS)
            user.password = nova_senha
            user.ultimo_acesso = datetime.utcnow()
            
            db.session.commit()
            
            flash('Senha alterada com sucesso! Agora você pode conectar no WiFi com sua nova senha.', 'success')
            return redirect(url_for('wifi.senha_alterada_sucesso'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao alterar senha: {str(e)}', 'error')
            return render_template('trocar_senha_wifi.html', username=username)
    
    # GET - Mostrar formulário
    return render_template('trocar_senha_wifi.html')

@wifi_bp.route('/senha-alterada-sucesso')
def senha_alterada_sucesso():
    """Página de confirmação de senha alterada"""
    return render_template('senha_alterada_sucesso.html')

# =============================================
# UPLOAD EM MASSA - NOVAS ROTAS
# =============================================

@wifi_bp.route('/wifi/upload', methods=['GET', 'POST'])
@login_required
@admin_required
def upload():
    """Upload em massa de usuários WiFi - COM PREVIEW"""
    from app.models.wifi import WiFiUser
    
    if request.method == 'POST':
        try:
            # Verificar se é confirmação final ou preview
            acao = request.form.get('acao', 'preview')
            
            if acao == 'confirmar_importacao':
                # PROCESSAMENTO FINAL - importar usuários válidos
                dados_validos = request.form.get('dados_validos')
                if dados_validos:
                    import json
                    usuarios_para_importar = json.loads(dados_validos)
                    
                    # ✅ CORREÇÃO: Fazer o processamento DENTRO do contexto da sessão
                    result = None
                    try:
                        result = importar_usuarios_validos(usuarios_para_importar)
                        
                        if result['success']:
                            flash(f"✅ {result['message']}", 'success')
                            
                            # ✅ CORREÇÃO: Passar dados via URL em vez de session
                            if result.get('tokens_gerados'):
                                # Codificar dados para URL
                                import json
                                import base64
                                tokens_json = json.dumps(result['tokens_gerados'])
                                tokens_encoded = base64.urlsafe_b64encode(tokens_json.encode()).decode()
                                
                                # Redirecionar com dados na URL
                                return redirect(url_for('wifi.upload_sucesso', 
                                                      tokens=tokens_encoded, 
                                                      success_count=result['success_count']))
                            
                            if result['errors']:
                                flash(f"⚠️ {len(result['errors'])} avisos durante a importação", 'warning')
                        else:
                            flash(f"❌ {result['message']}", 'error')
                        
                    except Exception as e:
                        db.session.rollback()
                        flash(f'❌ Erro durante a importação: {str(e)}', 'error')
                        return redirect(url_for('wifi.upload'))
                    
                    return redirect(url_for('wifi.upload'))
                else:
                    flash('Nenhum dado válido para importar.', 'error')
                    return redirect(url_for('wifi.upload'))
            
            # PREVIEW - validar arquivo e mostrar preview
            if 'file' not in request.files:
                flash('Nenhum arquivo selecionado.', 'error')
                return redirect(url_for('wifi.upload'))
            
            file = request.files['file']
            if file.filename == '':
                flash('Nenhum arquivo selecionado.', 'error')
                return redirect(url_for('wifi.upload'))
            
            if not file.filename.lower().endswith(('.xlsx', '.xls')):
                flash('Por favor, selecione um arquivo Excel (.xlsx ou .xls).', 'error')
                return redirect(url_for('wifi.upload'))
            
            # Validar arquivo e gerar preview
            result = validar_arquivo_xlsx(file)
            
            if result['success']:
                # Mostrar página de preview
                return render_template('upload_preview.html', 
                                    preview_data=result['preview_data'],
                                    total_linhas=result['total_linhas'],
                                    linhas_validas=result['linhas_validas'],
                                    linhas_com_erro=result['linhas_com_erro'],
                                    arquivo_nome=file.filename)
            else:
                flash(f"❌ {result['message']}", 'error')
                return redirect(url_for('wifi.upload'))
            
        except Exception as e:
            flash(f'Erro ao processar upload: {str(e)}', 'error')
            return redirect(url_for('wifi.upload'))
    
    # GET - Mostrar página de upload inicial
    try:
        total_usuarios = WiFiUser.query.count()
        return render_template('upload.html', total_usuarios=total_usuarios)
    except Exception as e:
        flash(f'Erro ao carregar página: {str(e)}', 'error')
        return render_template('upload.html', total_usuarios=0)

@wifi_bp.route('/wifi/download-template')
@login_required
@admin_required
def download_template():
    """Download do template XLSX para upload - SEM PANDAS"""
    try:
        from io import BytesIO
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from flask import send_file
        
        # Criar workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Usuarios_WiFi"
        
        # Cabeçalhos
        headers = [
            'nome_completo', 'email', 'escola', 'grupo', 
            'telefone', 'cpf', 'rg', 'matricula'
        ]
        
        # Adicionar cabeçalhos com formatação
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        
        # Dados de exemplo
        exemplo_dados = [
            ['João da Silva', 'joao.silva@educa.com', 'EM_CENTRO', 'Professores', '(11) 99999-9999', '123.456.789-00', '12.345.678-9', '2024001'],
            ['Maria Santos', 'maria.santos@educa.com', 'EE_JARDIM', 'Alunos', '(11) 88888-8888', '987.654.321-00', '98.765.432-1', '2024002'],
            ['Pedro Oliveira', 'pedro.oliveira@educa.com', 'EM_CENTRO', 'Funcionários', '(11) 77777-7777', '111.222.333-44', '11.222.333-4', '2024003']
        ]
        
        # Adicionar dados de exemplo
        for row_idx, row_data in enumerate(exemplo_dados, 2):
            for col_idx, value in enumerate(row_data, 1):
                ws.cell(row=row_idx, column=col_idx, value=value)
        
        # Adicionar instruções
        instrucoes = [
            "INSTRUÇÕES:",
            "1. Preencha os dados dos usuários nas linhas abaixo (apague os exemplos)",
            "2. Campos obrigatórios: nome_completo, email, escola, grupo",
            "3. Escola deve ser um código existente no sistema (ex: EM_CENTRO, EE_JARDIM)",
            "4. Grupos válidos: Professores, Alunos, Funcionários, Outros",
            "5. Não altere os nomes das colunas na primeira linha",
            "6. Telefone, CPF, RG e matrícula são opcionais",
            "7. Salve o arquivo e faça o upload no sistema"
        ]
        
        for idx, instrucao in enumerate(instrucoes, len(exemplo_dados) + 4):
            ws.cell(row=idx, column=1, value=instrucao)
        
        # Ajustar largura das colunas
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))
            adjusted_width = min(max_length + 2, 30)
            ws.column_dimensions[column_letter].width = adjusted_width
        
        # Salvar para BytesIO
        output = BytesIO()
        wb.save(output)
        output.seek(0)
        
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name='template_usuarios_wifi.xlsx'
        )
        
    except Exception as e:
        flash(f'Erro ao gerar template: {str(e)}', 'error')
        return redirect(url_for('wifi.upload'))

def processar_upload_xlsx(file):
    """Processa o arquivo XLSX e importa usuários - SEM PANDAS"""
    try:
        from openpyxl import load_workbook
        from app.models.school import School
        
        # Carregar workbook
        wb = load_workbook(filename=BytesIO(file.read()))
        ws = wb.active
        
        # Ler cabeçalhos
        headers = []
        for cell in ws[1]:
            headers.append(cell.value.lower() if cell.value else '')
        
        # Verificar colunas obrigatórias
        required_columns = ['nome_completo', 'email', 'escola', 'grupo']
        missing_columns = [col for col in required_columns if col not in headers]
        
        if missing_columns:
            return {
                'success': False,
                'message': f'Colunas obrigatórias faltando: {", ".join(missing_columns)}'
            }
        
        # Validar grupos
        valid_groups = ['Professores', 'Alunos', 'Funcionários', 'Outros']
        
        success_count = 0
        error_count = 0
        errors = []
        
        # Processar cada linha (começando da linha 2)
        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), 2):
            # Pular linhas vazias
            if not row or not row[headers.index('nome_completo')]:
                continue
            
            try:
                # Mapear valores pelas colunas
                row_data = {}
                for idx, header in enumerate(headers):
                    if idx < len(row):
                        row_data[header] = row[idx]
                    else:
                        row_data[header] = None
                
                nome_completo = str(row_data['nome_completo']).strip()
                email = str(row_data['email']).strip().lower() if row_data['email'] else ''
                escola = str(row_data['escola']).strip().upper() if row_data['escola'] else ''
                grupo = str(row_data['grupo']).strip() if row_data['grupo'] else ''
                
                # Validações básicas
                if not nome_completo or not email:
                    errors.append(f"Linha {row_idx}: Nome completo e email são obrigatórios")
                    error_count += 1
                    continue
                
                if '@' not in email:
                    errors.append(f"Linha {row_idx}: Email '{email}' inválido")
                    error_count += 1
                    continue
                
                # Validar escola
                school = School.query.filter_by(code=escola).first()
                if not school:
                    errors.append(f"Linha {row_idx}: Escola '{escola}' não encontrada")
                    error_count += 1
                    continue
                
                # Validar grupo
                if grupo not in valid_groups:
                    errors.append(f"Linha {row_idx}: Grupo '{grupo}' inválido. Use: {', '.join(valid_groups)}")
                    error_count += 1
                    continue
                
                # Gerar username do email
                username = email.split('@')[0].lower()
                
                # Verificar se usuário já existe
                if WiFiUser.query.filter_by(username=username).first():
                    errors.append(f"Linha {row_idx}: Usuário '{username}' já existe")
                    error_count += 1
                    continue
                
                # Criar usuário
                user = WiFiUser(
                    username=username,
                    password="trocar123",
                    school_id=school.id,
                    grupo=grupo,
                    nome_completo=nome_completo,
                    email=email
                )
                
                # Campos opcionais
                if 'telefone' in row_data and row_data['telefone']:
                    user.telefone = str(row_data['telefone']).strip()
                
                if 'cpf' in row_data and row_data['cpf']:
                    user.cpf = str(row_data['cpf']).strip()
                
                if 'rg' in row_data and row_data['rg']:
                    user.rg = str(row_data['rg']).strip()
                
                if 'matricula' in row_data and row_data['matricula']:
                    user.matricula = str(row_data['matricula']).strip()
                
                # Aplicar formatações
                user.before_save()
                
                db.session.add(user)
                success_count += 1
                
            except Exception as e:
                errors.append(f"Linha {row_idx}: Erro - {str(e)}")
                error_count += 1
                continue
        
        # Commit das alterações
        if success_count > 0:
            db.session.commit()
        
        return {
            'success': True,
            'message': f'Importação concluída: {success_count} usuários criados, {error_count} erros',
            'success_count': success_count,
            'error_count': error_count,
            'errors': errors
        }
        
    except Exception as e:
        db.session.rollback()
        return {
            'success': False,
            'message': f'Erro ao processar arquivo: {str(e)}'
        }


def validar_arquivo_xlsx(file):
    """Valida arquivo XLSX e retorna dados para preview - SEM SALVAR NO BANCO"""
    try:
        from openpyxl import load_workbook
        from app.models.school import School
        
        # Carregar workbook
        wb = load_workbook(filename=BytesIO(file.read()))
        ws = wb.active
        
        # Ler cabeçalhos
        headers = []
        for cell in ws[1]:
            headers.append(cell.value.lower() if cell.value else '')
        
        # Verificar colunas obrigatórias
        required_columns = ['nome_completo', 'email', 'escola', 'grupo']
        missing_columns = [col for col in required_columns if col not in headers]
        
        if missing_columns:
            return {
                'success': False,
                'message': f'Colunas obrigatórias faltando: {", ".join(missing_columns)}'
            }
        
        # Validar grupos
        valid_groups = ['Professores', 'Alunos', 'Funcionários', 'Outros']
        
        preview_data = []
        total_linhas = 0
        linhas_validas = 0
        linhas_com_erro = 0
        
        # Processar cada linha (começando da linha 2)
        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), 2):
            # Pular linhas vazias
            if not row or not any(cell for cell in row):
                continue
            
            total_linhas += 1
            
            # Mapear valores pelas colunas
            row_data = {}
            for idx, header in enumerate(headers):
                if idx < len(row):
                    row_data[header] = row[idx]
                else:
                    row_data[header] = None
            
            # Dados básicos
            nome_completo = str(row_data['nome_completo']).strip() if row_data['nome_completo'] else ''
            email = str(row_data['email']).strip().lower() if row_data['email'] else ''
            escola = str(row_data['escola']).strip().upper() if row_data['escola'] else ''
            grupo = str(row_data['grupo']).strip() if row_data['grupo'] else ''
            
            # Validar linha
            linha_valida = True
            erros = []
            
            # Validar campos obrigatórios
            if not nome_completo:
                erros.append('Nome completo é obrigatório')
                linha_valida = False
            
            if not email:
                erros.append('Email é obrigatório')
                linha_valida = False
            elif '@' not in email:
                erros.append('Email inválido')
                linha_valida = False
            
            if not escola:
                erros.append('Escola é obrigatória')
                linha_valida = False
            else:
                # Validar escola existe
                school = School.query.filter_by(code=escola).first()
                if not school:
                    erros.append(f'Escola "{escola}" não encontrada')
                    linha_valida = False
            
            if not grupo:
                erros.append('Grupo é obrigatório')
                linha_valida = False
            elif grupo not in valid_groups:
                erros.append(f'Grupo "{grupo}" inválido. Use: {", ".join(valid_groups)}')
                linha_valida = False
            
            # Validar username único (apenas se linha for válida até agora)
            if linha_valida:
                username = email.split('@')[0].lower()
                usuario_existente = WiFiUser.query.filter_by(username=username).first()
                if usuario_existente:
                    erros.append(f'Usuário "{username}" já existe')
                    linha_valida = False
            
            # Campos opcionais formatados
            telefone_raw = str(row_data['telefone']).strip() if row_data.get('telefone') else ''
            
            # APLICAR FORMATAÇÃO DO TELEFONE NO PREVIEW (igual ao formulário manual)
            telefone_formatado = ''
            if telefone_raw:
                telefone_clean = ''.join(filter(str.isdigit, telefone_raw))
                
                # Garantir formato 55XXXXXXXXXXX
                if telefone_clean and not telefone_clean.startswith('55'):
                    telefone_clean = '55' + telefone_clean
                
                # Formatar para exibição amigável
                if telefone_clean:
                    if len(telefone_clean) == 13:  # 55 + 11 dígitos (celular)
                        telefone_formatado = re.sub(r'(\d{2})(\d{2})(\d{5})(\d{4})', r'+\1 (\2) \3-\4', telefone_clean)
                    elif len(telefone_clean) == 12:  # 55 + 10 dígitos (fixo)
                        telefone_formatado = re.sub(r'(\d{2})(\d{2})(\d{4})(\d{4})', r'+\1 (\2) \3-\4', telefone_clean)
                    elif len(telefone_clean) == 11:  # Apenas 11 dígitos (sem 55)
                        telefone_formatado = re.sub(r'(\d{2})(\d{5})(\d{4})', r'+55 (\1) \2-\3', telefone_clean)
                    else:
                        telefone_formatado = telefone_clean
            
            cpf = str(row_data['cpf']).strip() if row_data.get('cpf') else ''
            rg = str(row_data['rg']).strip() if row_data.get('rg') else ''
            matricula = str(row_data['matricula']).strip() if row_data.get('matricula') else ''
            
            # Gerar username para preview
            username = email.split('@')[0].lower() if '@' in email else ''
            
            # Adicionar ao preview
            preview_data.append({
                'linha': row_idx,
                'dados': {
                    'nome_completo': nome_completo,
                    'email': email,
                    'username': username,
                    'escola': escola,
                    'grupo': grupo,
                    'telefone': telefone_formatado,  # Usar telefone formatado
                    'telefone_raw': telefone_raw,    # Manter original para referência
                    'cpf': cpf,
                    'rg': rg,
                    'matricula': matricula
                },
                'valida': linha_valida,
                'erros': erros
            })
            
            if linha_valida:
                linhas_validas += 1
            else:
                linhas_com_erro += 1
        
        return {
            'success': True,
            'preview_data': preview_data,
            'total_linhas': total_linhas,
            'linhas_validas': linhas_validas,
            'linhas_com_erro': linhas_com_erro
        }
        
    except Exception as e:
        return {
            'success': False,
            'message': f'Erro ao validar arquivo: {str(e)}'
        }

def importar_usuarios_validos(usuarios_para_importar):
    """Importa usuários válidos confirmados no preview - COM TOKENS AUTOMÁTICOS"""
    try:
        from app.models.school import School
        from flask import request
        
        success_count = 0
        error_count = 0
        errors = []
        usuarios_com_tokens = []  # ✅ NOVO: Para relatório de tokens
        
        for usuario_data in usuarios_para_importar:
            try:
                linha = usuario_data['linha']
                dados = usuario_data['dados']
                
                # Validar novamente (segurança extra)
                escola = dados['escola']
                email = dados['email']
                
                school = School.query.filter_by(code=escola).first()
                if not school:
                    errors.append(f"Linha {linha}: Escola '{escola}' não encontrada")
                    error_count += 1
                    continue
                
                # Verificar se usuário já foi criado (proteção contra duplicação)
                username = email.split('@')[0].lower()
                if WiFiUser.query.filter_by(username=username).first():
                    errors.append(f"Linha {linha}: Usuário '{username}' já existe no sistema")
                    error_count += 1
                    continue
                
                # Criar usuário
                user = WiFiUser(
                    username=username,
                    password="trocar123",
                    school_id=school.id,
                    grupo=dados['grupo'],
                    nome_completo=dados['nome_completo'],
                    email=email
                )
                
                # Campos opcionais
                if dados.get('telefone'):
                    # APLICAR FORMATAÇÃO AUTOMÁTICA DO TELEFONE (igual ao formulário manual)
                    telefone = dados['telefone']
                    telefone_clean = ''.join(filter(str.isdigit, telefone))
                    
                    # Garantir formato 55XXXXXXXXXXX (igual ao formulário manual)
                    if telefone_clean and not telefone_clean.startswith('55'):
                        telefone_clean = '55' + telefone_clean
                    
                    # Formatar para exibição amigável (igual ao formulário manual)
                    if telefone_clean:
                        if len(telefone_clean) == 13:  # 55 + 11 dígitos (celular)
                            telefone_formatado = re.sub(r'(\d{2})(\d{2})(\d{5})(\d{4})', r'+\1 (\2) \3-\4', telefone_clean)
                        elif len(telefone_clean) == 12:  # 55 + 10 dígitos (fixo)
                            telefone_formatado = re.sub(r'(\d{2})(\d{2})(\d{4})(\d{4})', r'+\1 (\2) \3-\4', telefone_clean)
                        elif len(telefone_clean) == 11:  # Apenas 11 dígitos (sem 55)
                            telefone_formatado = re.sub(r'(\d{2})(\d{5})(\d{4})', r'+55 (\1) \2-\3', telefone_clean)
                        else:
                            telefone_formatado = telefone_clean
                        
                        user.telefone = telefone_formatado
                
                if dados.get('cpf'):
                    user.cpf = dados['cpf']
                
                if dados.get('rg'):
                    user.rg = dados['rg']
                
                if dados.get('matricula'):
                    user.matricula = dados['matricula']
                
                # Aplicar formatações
                user.before_save()
                
                db.session.add(user)
                db.session.flush()  # ✅ IMPORTANTE: Para obter o ID do usuário
                
                # ✅ CORREÇÃO: GERAR TOKEN AUTOMATICAMENTE (como no sistema anterior)
                token = user.gerar_token_primeiro_acesso(criado_por="upload_massa")
                if token:
                    try:
                        # ✅ TENTAR usar link encurtado, mas se falhar usar original
                        link_curto = token.get_short_link(request.host_url)
                    except Exception as e:
                        print(f"⚠️ Erro ao encurtar URL, usando original: {e}")
                        link_curto = f"{request.host_url}trocar-senha?token={token.token}"
                    
                    usuarios_com_tokens.append({
                        'username': user.username,
                        'nome_completo': user.nome_completo,
                        'token': token.token,
                        'link': link_curto,
                        'telefone': user.telefone,
                        'email': user.email
                    })
                    print(f"✅ Token gerado para {user.username}")
                else:
                    print(f"⚠️ Não foi possível gerar token para {user.username}")
                
                success_count += 1
                
            except Exception as e:
                errors.append(f"Linha {linha}: Erro na importação - {str(e)}")
                error_count += 1
                continue
        
        # Commit final
        if success_count > 0:
            db.session.commit()
        
        return {
            'success': True,
            'message': f'Importação concluída: {success_count} usuários criados com sucesso',
            'success_count': success_count,
            'error_count': error_count,
            'errors': errors,
            'tokens_gerados': usuarios_com_tokens  # ✅ NOVO: Para relatório
        }
        
    except Exception as e:
        db.session.rollback()
        return {
            'success': False,
            'message': f'Erro durante a importação: {str(e)}'
        }

@wifi_bp.route('/wifi/upload-sucesso')
@login_required
@admin_required
def upload_sucesso():
    """Página de sucesso após upload com modal de tokens - VERSÃO CORRIGIDA"""
    try:
        # ✅ CORREÇÃO: Buscar dados da URL em vez da session
        tokens_encoded = request.args.get('tokens')
        success_count = request.args.get('success_count', 0, type=int)
        
        tokens_gerados = []
        if tokens_encoded:
            import base64
            import json
            try:
                tokens_json = base64.urlsafe_b64decode(tokens_encoded).decode()
                tokens_gerados = json.loads(tokens_json)
                
                # ✅ SALVAR NA SESSION TAMBÉM para o PDF usar
                session['ultimo_upload_tokens'] = tokens_gerados
                session['ultimo_upload_success_count'] = success_count
                
            except Exception as e:
                print(f"❌ Erro ao decodificar tokens: {e}")
                flash('Erro ao carregar dados do upload.', 'error')
                return redirect(url_for('wifi.upload'))
        
        total_usuarios = WiFiUser.query.count()
        
        return render_template('upload_sucesso.html', 
                             tokens_gerados=tokens_gerados,
                             success_count=success_count,
                             total_usuarios=total_usuarios)
                             
    except Exception as e:
        flash(f'Erro ao carregar página de sucesso: {str(e)}', 'error')
        return redirect(url_for('wifi.upload'))

# =============================================
# NOTIFICAÇÕES WHATSAPP - NOVAS FUNÇÕES
# =============================================

def get_template_whatsapp_padrao():
    """Retorna template padrão para WhatsApp - DO SISTEMA ANTERIOR"""
    return '''Olá {nome}! 

Sua conta WiFi foi criada! 

👤 *Usuário:* {usuario}
🏫 *Escola:* {escola}  
👥 *Grupo:* {grupo}

🔗 *Link de acesso:* {link}

*Instruções:*
1. Acesse o link acima
2. Defina sua senha pessoal
3. Use as credenciais para conectar no WiFi

⚠️ *Este link expira em 30 dias.*'''

@wifi_bp.route('/api/notificacoes/enviar-whatsapp', methods=['POST'])
@login_required
@admin_required
def api_enviar_notificacoes_whatsapp():
    """API para enviar notificações WhatsApp em lote"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'Dados não fornecidos'}), 400
        
        usuarios_selecionados = data.get('usuarios', [])
        mensagem_personalizada = data.get('mensagem', '').strip()
        
        if not usuarios_selecionados:
            return jsonify({'success': False, 'error': 'Nenhum usuário selecionado'}), 400
        
        from app.services.whatsapp_service import whatsapp_service
        
        resultados = []
        sucessos = 0
        erros = 0
        
        for usuario in usuarios_selecionados:
            try:
                username = usuario.get('username')
                telefone = usuario.get('telefone')
                nome_completo = usuario.get('nome_completo')
                
                if not telefone:
                    resultados.append({
                        'username': username,
                        'sucesso': False,
                        'mensagem': 'Usuário sem telefone cadastrado'
                    })
                    erros += 1
                    continue
                
                # Buscar token ativo para o link
                user = WiFiUser.query.filter_by(username=username).first()
                if not user:
                    resultados.append({
                        'username': username,
                        'sucesso': False,
                        'mensagem': 'Usuário não encontrado'
                    })
                    erros += 1
                    continue
                
                token_ativo = user.obter_token_ativo()
                if not token_ativo:
                    resultados.append({
                        'username': username,
                        'sucesso': False,
                        'mensagem': 'Nenhum token ativo encontrado'
                    })
                    erros += 1
                    continue
                
                # ✅ CORREÇÃO: Usar link encurtado
                link = token_ativo.get_short_link(request.host_url)
                print(f"📱 WhatsApp - Link encurtado para {username}: {link}")
                            
                # Preparar mensagem
                if mensagem_personalizada:
                    mensagem = mensagem_personalizada
                else:
                    mensagem = get_template_whatsapp_padrao()
                            
                # Substituir variáveis
                mensagem_final = mensagem.replace('{nome}', nome_completo or username)
                mensagem_final = mensagem_final.replace('{usuario}', username)
                mensagem_final = mensagem_final.replace('{link}', link)  # ← AGORA COM LINK CURTO
                mensagem_final = mensagem_final.replace('{escola}', user.school.name if user.school else '')
                mensagem_final = mensagem_final.replace('{grupo}', user.grupo or '')
                
                # Enviar via WhatsApp
                resultado = whatsapp_service.send_message(telefone, mensagem_final)
                
                if resultado.get('success'):
                    resultados.append({
                        'username': username,
                        'sucesso': True,
                        'mensagem': 'Notificação enviada com sucesso',
                        'message_id': resultado.get('messageId')
                    })
                    sucessos += 1
                else:
                    resultados.append({
                        'username': username,
                        'sucesso': False,
                        'mensagem': resultado.get('error', 'Erro desconhecido')
                    })
                    erros += 1
                
            except Exception as e:
                resultados.append({
                    'username': usuario.get('username', 'Desconhecido'),
                    'sucesso': False,
                    'mensagem': f'Erro: {str(e)}'
                })
                erros += 1
        
        return jsonify({
            'success': True,
            'resultados': resultados,
            'resumo': {
                'total': len(usuarios_selecionados),
                'sucessos': sucessos,
                'erros': erros
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

def get_template_whatsapp_padrao():
    """Retorna template padrão para WhatsApp - DO SISTEMA ANTERIOR"""
    return '''Olá {nome}! 

Sua conta WiFi foi criada! 

👤 *Usuário:* {usuario}
🏫 *Escola:* {escola}  
👥 *Grupo:* {grupo}

🔗 *Link de acesso:* {link}

*Instruções:*
1. Acesse o link acima
2. Defina sua senha pessoal
3. Use as credenciais para conectar no WiFi

⚠️ *Este link expira em 30 dias.*'''

# =============================================
# ROTAS DE TOKENS (MANTIDAS PARA COMPATIBILIDADE)
# =============================================

@wifi_bp.route('/trocar-senha', methods=['GET', 'POST'])
def trocar_senha_token():
    """Página para trocar senha via token"""
    token = request.args.get('token') or request.form.get('token')
    
    if request.method == 'GET':
        if not token:
            flash('Token não fornecido.', 'error')
            return render_template('trocar_senha_token.html', token_valido=False)
        
        # Validar token
        token_obj = WiFiToken.query.filter_by(token=token, used=False).first()
        if not token_obj or token_obj.expires_at < datetime.utcnow():
            flash('Token inválido ou expirado.', 'error')
            return render_template('trocar_senha_token.html', token_valido=False)
        
        return render_template('trocar_senha_token.html', 
                             token=token, 
                             token_valido=True, 
                             username=token_obj.username)
    
    elif request.method == 'POST':
        nova_senha = request.form.get('nova_senha')
        confirmar_senha = request.form.get('confirmar_senha')
        token = request.form.get('token')
        
        if not token:
            flash('Token não fornecido.', 'error')
            return render_template('trocar_senha_token.html', token_valido=False)
        
        # Validar token novamente
        token_obj = WiFiToken.query.filter_by(token=token, used=False).first()
        if not token_obj or token_obj.expires_at < datetime.utcnow():
            flash('Token inválido ou expirado.', 'error')
            return render_template('trocar_senha_token.html', token_valido=False)
        
        if not nova_senha or not confirmar_senha:
            flash('Preencha todos os campos.', 'error')
            return render_template('trocar_senha_token.html', 
                                 token=token, 
                                 token_valido=True, 
                                 username=token_obj.username)
        
        if nova_senha != confirmar_senha:
            flash('As senhas não coincidem.', 'error')
            return render_template('trocar_senha_token.html', 
                                 token=token, 
                                 token_valido=True, 
                                 username=token_obj.username)
        
        if len(nova_senha) < 6:
            flash('A senha deve ter pelo menos 6 caracteres.', 'error')
            return render_template('trocar_senha_token.html', 
                                 token=token, 
                                 token_valido=True, 
                                 username=token_obj.username)
        
        # Buscar usuário WiFi
        wifi_user = WiFiUser.query.filter_by(username=token_obj.username).first()
        if not wifi_user:
            flash('Usuário não encontrado no sistema.', 'error')
            return render_template('trocar_senha_token.html', 
                                 token=token, 
                                 token_valido=True, 
                                 username=token_obj.username)
        
        try:
            # Atualizar senha (implementar integração com FreeRADIUS)
            wifi_user.password = nova_senha  # Será criptografada pelo FreeRADIUS
            wifi_user.ultimo_acesso = datetime.utcnow()
            
            # Marcar token como usado
            token_obj.mark_used()
            
            db.session.commit()
            
            flash('Senha alterada com sucesso!', 'success')
            return render_template('token_success.html', username=token_obj.username)
            
        except Exception as e:
            flash('Erro ao alterar senha no sistema.', 'error')
            return render_template('trocar_senha_token.html', 
                                 token=token, 
                                 token_valido=True, 
                                 username=token_obj.username)

# APIs para tokens (MANTIDAS)
@wifi_bp.route('/limpar-tokens-expirados', methods=['POST'])
@login_required
@admin_required
def limpar_tokens_expirados():
    """Remove tokens expirados e usados"""
    try:
        tokens_excluidos = WiFiToken.query.filter(
            (WiFiToken.used == True) | (WiFiToken.expires_at < datetime.utcnow())
        ).delete()
        
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': f'{tokens_excluidos} tokens expirados/usados removidos com sucesso!'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Erro ao limpar tokens: {str(e)}'})

@wifi_bp.route('/excluir-token/<int:token_id>', methods=['POST'])
@login_required
@admin_required
def excluir_token_individual(token_id):
    """Exclui um token específico"""
    try:
        token = WiFiToken.query.get_or_404(token_id)
        db.session.delete(token)
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': f'Token do usuário "{token.username}" excluído com sucesso!'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Erro ao excluir token: {str(e)}'})


# =============================================
# GERAÇÃO DE PDF - NOVAS ROTAS
# =============================================

@wifi_bp.route('/wifi/gerar-pdf-usuarios')
@login_required
@admin_required
def gerar_pdf_usuarios():
    """Gera PDF com usuários - VERSÃO CORRIGIDA E FLEXÍVEL"""
    try:
        # ✅ CORREÇÃO: Tentar múltiplas fontes de dados
        tokens_gerados = []
        
        # 1. Tentar da session primeiro
        tokens_gerados = session.get('ultimo_upload_tokens', [])
        
        # 2. Se não tiver na session, tentar da URL
        if not tokens_gerados:
            tokens_encoded = request.args.get('tokens')
            if tokens_encoded:
                import base64
                import json
                try:
                    tokens_json = base64.urlsafe_b64decode(tokens_encoded).decode()
                    tokens_gerados = json.loads(tokens_json)
                except Exception as e:
                    print(f"❌ Erro ao decodificar tokens da URL: {e}")
        
        # 3. Se ainda não tiver dados, tentar buscar os últimos usuários criados
        if not tokens_gerados:
            # Buscar últimos 20 usuários criados
            recent_users = WiFiUser.query.order_by(WiFiUser.data_criacao.desc()).limit(20).all()
            for user in recent_users:
                token_ativo = user.obter_token_ativo()
                if token_ativo:
                    tokens_gerados.append({
                        'username': user.username,
                        'nome_completo': user.nome_completo,
                        'link': f"{request.host_url}trocar-senha?token={token_ativo.token}",
                        'escola': user.school.name if user.school else '',
                        'grupo': user.grupo
                    })
        
        if not tokens_gerados:
            flash('❌ Nenhum dado de usuário encontrado para gerar PDF.', 'error')
            return redirect(url_for('wifi.upload'))
        
        from app.services.pdf_service import PDFService
        
        # Buscar nome da escola
        escola_nome = None
        if tokens_gerados:
            primeiro_usuario = WiFiUser.query.filter_by(username=tokens_gerados[0]['username']).first()
            if primeiro_usuario and primeiro_usuario.school:
                escola_nome = primeiro_usuario.school.name
        
        # Preparar dados para o PDF
        usuarios_pdf = []
        for token_info in tokens_gerados:
            user = WiFiUser.query.filter_by(username=token_info['username']).first()
            if user:
                usuarios_pdf.append({
                    'nome_completo': token_info.get('nome_completo', user.nome_completo),
                    'username': token_info['username'],
                    'escola': user.school.name if user.school else token_info.get('escola', ''),
                    'grupo': user.grupo,
                    'link': token_info.get('link', '')
                })
        
        if not usuarios_pdf:
            flash('❌ Nenhum usuário válido encontrado para gerar PDF.', 'error')
            return redirect(url_for('wifi.upload'))
        
        # Gerar PDF
        pdf_service = PDFService()
        pdf_buffer = pdf_service.gerar_pdf_usuarios(usuarios_pdf, escola_nome)
        
        if not pdf_buffer:
            flash('❌ Erro ao gerar PDF.', 'error')
            return redirect(url_for('wifi.upload'))
        
        # Nome do arquivo
        from datetime import datetime
        filename = f"usuarios_wifi_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
        if escola_nome:
            escola_clean = ''.join(c for c in escola_nome if c.isalnum() or c in (' ', '-', '_')).rstrip()
            escola_clean = escola_clean.replace(' ', '_')
            filename = f"usuarios_wifi_{escola_clean}_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
        
        print(f"✅ PDF gerado com sucesso: {len(usuarios_pdf)} usuários")
        
        return send_file(
            pdf_buffer,
            as_attachment=True,
            download_name=filename,
            mimetype='application/pdf'
        )
        
    except Exception as e:
        print(f"❌ Erro crítico ao gerar PDF: {e}")
        flash(f'❌ Erro ao gerar PDF: {str(e)}', 'error')
        return redirect(url_for('wifi.upload'))

@wifi_bp.route('/wifi/limpar-session-upload')
@login_required
@admin_required
def limpar_session_upload():
    """Limpa dados de upload da session"""
    try:
        session.pop('ultimo_upload_tokens', None)
        session.pop('ultimo_upload_success_count', None)
        flash('✅ Dados de upload limpos da sessão.', 'success')
        return redirect(url_for('wifi.upload'))
    except Exception as e:
        flash(f'Erro ao limpar sessão: {str(e)}', 'error')
        return redirect(url_for('wifi.upload'))


@wifi_bp.route('/teste-encurtador')
def teste_encurtador():
    """Rota temporária para testar o encurtador"""
    try:
        from app.services.url_shortener import url_shortener
        
        url_longa = f"{request.host_url}trocar-senha?token=testetoken1234567890abcdef"
        url_curta = url_shortener.encurtar_url(url_longa)
        
        return jsonify({
            'sucesso': True,
            'url_longa': url_longa,
            'url_curta': url_curta,
            'comprimento_original': len(url_longa),
            'comprimento_encurtado': len(url_curta)
        })
    except Exception as e:
        return jsonify({'sucesso': False, 'erro': str(e)})

@wifi_bp.route('/url-shortener-stats')
@login_required
@admin_required
def url_shortener_stats():
    """Mostra estatísticas do encurtador"""
    stats = url_shortener.get_stats()
    return jsonify(stats)


@wifi_bp.route('/clear-url-cache')
@login_required
@admin_required
def clear_url_cache():
    """Limpa cache do encurtador"""
    cleared = url_shortener.clear_cache()
    return jsonify({'success': True, 'cleared_entries': cleared})