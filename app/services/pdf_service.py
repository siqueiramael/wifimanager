# -*- coding: utf-8 -*-
from reportlab.lib.pagesizes import A4, letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics import renderPDF
from io import BytesIO
import os
from datetime import datetime
import qrcode
import base64

class PDFService:
    """Serviço para geração de PDFs - VERSÃO MELHORADA COM LAYOUT AMIGÁVEL"""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
    
    def gerar_pdf_usuarios(self, usuarios_data, escola_nome=None):
        """Gera PDF com lista de usuários e QR codes - LAYOUT MELHORADO"""
        try:
            buffer = BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=36,
                leftMargin=36,
                topMargin=36,
                bottomMargin=36
            )
            
            elements = []
            
            # Cabeçalho melhorado
            elements.extend(self._gerar_cabecalho(escola_nome))
            elements.append(Spacer(1, 20))
            
            # Instruções
            elements.extend(self._gerar_instrucoes())
            elements.append(Spacer(1, 25))
            
            # Gerar cards para cada usuário
            for i, usuario in enumerate(usuarios_data):
                user_card = self._gerar_card_usuario(usuario)
                elements.extend(user_card)
                
                # Adicionar separador entre usuários (exceto no último)
                if i < len(usuarios_data) - 1:
                    elements.append(Spacer(1, 15))
                    elements.append(self._gerar_separador())
                    elements.append(Spacer(1, 15))
            
            # Rodapé
            elements.append(Spacer(1, 25))
            elements.extend(self._gerar_rodape())
            
            # Gerar PDF
            doc.build(elements)
            buffer.seek(0)
            
            return buffer
            
        except Exception as e:
            print(f"❌ Erro ao gerar PDF melhorado: {e}")
            # Fallback para PDF simples
            return self.gerar_pdf_simples(usuarios_data, escola_nome)
    
    def _gerar_cabecalho(self, escola_nome=None):
        """Gera cabeçalho do PDF"""
        elements = []
        
        # Título principal
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=18,
            spaceAfter=12,
            alignment=1,  # Center
            textColor=colors.HexColor('#2c3e50'),
            fontName='Helvetica-Bold'
        )
        
        titulo = "CREDENCIAIS DE ACESSO WiFi"
        elements.append(Paragraph(titulo, title_style))
        
        # Subtítulo com nome da escola
        if escola_nome:
            subtitle_style = ParagraphStyle(
                'Subtitle',
                parent=self.styles['Heading2'],
                fontSize=14,
                spaceAfter=20,
                alignment=1,
                textColor=colors.HexColor('#34495e')
            )
            elements.append(Paragraph(escola_nome.upper(), subtitle_style))
        
        # Data de geração
        date_style = ParagraphStyle(
            'DateStyle',
            parent=self.styles['Normal'],
            fontSize=10,
            alignment=1,
            textColor=colors.gray
        )
        elements.append(Paragraph(
            f"Gerado em: {datetime.now().strftime('%d/%m/%Y às %H:%M')}", 
            date_style
        ))
        
        return elements
    
    def _gerar_instrucoes(self):
        """Gera bloco de instruções"""
        elements = []
        
        instrucoes_style = ParagraphStyle(
            'Instrucoes',
            parent=self.styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor('#2c3e50'),
            backColor=colors.HexColor('#ecf0f1'),
            borderPadding=12,
            borderColor=colors.HexColor('#bdc3c7'),
            borderWidth=1,
            spaceAfter=15
        )
        
        instrucoes_text = """
        <b>📋 INSTRUÇÕES PARA PRIMEIRO ACESSO:</b><br/>
        <br/>
        1. <b>Escaneie o QR Code</b> ou acesse o link abaixo<br/>
        2. <b>Defina sua senha pessoal</b> no primeiro acesso<br/>
        3. <b>Use as credenciais</b> para conectar no WiFi<br/>
        4. Em caso de problemas, entre em contato com a administração<br/>
        <br/>
        <font color="#e74c3c"><b>⚠️ IMPORTANTE:</b> O link expira em 30 dias</font>
        """
        
        elements.append(Paragraph(instrucoes_text, instrucoes_style))
        return elements
    
    def _gerar_card_usuario(self, usuario):
        """Gera card individual para cada usuário"""
        elements = []
        
        # Card container style
        card_style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#ffffff')),
            ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#bdc3c7')),
            ('ROUNDEDCORNERS', [10, 10, 10, 10]),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ])
        
        # Dados do usuário (lado esquerdo)
        user_info_data = [
            [Paragraph(f"<b>👤 NOME COMPLETO:</b><br/>{usuario.get('nome_completo', '')}", self._get_info_style())],
            [Paragraph(f"<b>🔐 USUÁRIO:</b><br/>{usuario.get('username', '')}", self._get_info_style())],
            [Paragraph(f"<b>🏫 ESCOLA:</b><br/>{usuario.get('escola', '')}", self._get_info_style())],
            [Paragraph(f"<b>👥 GRUPO:</b><br/>{usuario.get('grupo', '')}", self._get_info_style())],
        ]
        
        user_info_table = Table(user_info_data, colWidths=[3.8*inch])
        user_info_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('RIGHTPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        
        # QR Code (lado direito)
        qr_content = []
        link = usuario.get('link', '')
        if link:
            qr_img = self._gerar_qr_code_image(link, size=1.6*inch)
            if qr_img:
                qr_content = [
                    [qr_img],
                    [Paragraph(f"<b>🔗 LINK DE ACESSO:</b>", self._get_info_style())],
                    [Paragraph(f"<font size='7'>{link}</font>", self._get_info_style())]
                ]
        
        qr_table = Table(qr_content, colWidths=[1.8*inch])
        qr_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ]))
        
        # Tabela principal do card
        card_data = [
            [user_info_table, qr_table]
        ]
        
        card_table = Table(card_data, colWidths=[3.8*inch, 1.8*inch])
        card_table.setStyle(card_style)
        
        elements.append(card_table)
        return elements
    
    def _gerar_qr_code_image(self, link, size=1.5*inch):
        """Gera imagem do QR Code a partir do link"""
        try:
            # Usando a mesma abordagem do sistema antigo
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(link)
            qr.make(fit=True)
            
            img = qr.make_image(fill_color="black", back_color="white")
            buffer = BytesIO()
            img.save(buffer, format="PNG")
            buffer.seek(0)
            
            # Converter para Image do ReportLab
            qr_img = Image(buffer, width=size, height=size)
            return qr_img
            
        except Exception as e:
            print(f"❌ Erro ao gerar QR code: {e}")
            return None
    
    def _get_info_style(self):
        """Retorna estilo para informações do usuário"""
        return ParagraphStyle(
            'InfoStyle',
            parent=self.styles['Normal'],
            fontSize=9,
            leading=11,
            spaceAfter=6,
            textColor=colors.HexColor('#2c3e50')
        )
    
    def _gerar_separador(self):
        """Gera separador entre usuários"""
        separator = Table([['']], colWidths=[5.6*inch])
        separator.setStyle(TableStyle([
            ('LINEABOVE', (0, 0), (0, 0), 0.5, colors.HexColor('#bdc3c7')),
            ('PADDING', (0, 0), (0, 0), 5),
        ]))
        return separator
    
    def _gerar_rodape(self):
        """Gera rodapé do PDF"""
        elements = []
        
        footer_style = ParagraphStyle(
            'Footer',
            parent=self.styles['Normal'],
            fontSize=8,
            alignment=1,
            textColor=colors.gray,
            spaceBefore=20
        )
        
        footer_text = f"""
        Sistema Wireless Manager • {datetime.now().strftime('%d/%m/%Y')} • Página <page/>
        """
        
        elements.append(Paragraph(footer_text, footer_style))
        return elements
    
    def gerar_pdf_simples(self, usuarios_data, escola_nome=None):
        """Versão simplificada do PDF (fallback)"""
        try:
            buffer = BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=18
            )
            
            elements = []
            
            # Título
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=self.styles['Heading1'],
                fontSize=16,
                spaceAfter=30,
                alignment=1,
                textColor=colors.HexColor('#2c3e50')
            )
            
            titulo = "LISTA DE USUÁRIOS WiFi"
            if escola_nome:
                titulo += f" - {escola_nome}"
            
            elements.append(Paragraph(titulo, title_style))
            elements.append(Spacer(1, 20))
            
            # Data
            date_style = ParagraphStyle(
                'DateStyle',
                parent=self.styles['Normal'],
                fontSize=10,
                alignment=1,
                textColor=colors.gray
            )
            elements.append(Paragraph(
                f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}", 
                date_style
            ))
            elements.append(Spacer(1, 30))
            
            # Tabela simplificada
            data = [['Nome Completo', 'Usuário', 'Escola', 'Grupo', 'Link de Acesso']]
            
            for usuario in usuarios_data:
                data.append([
                    usuario.get('nome_completo', ''),
                    usuario.get('username', ''),
                    usuario.get('escola', ''),
                    usuario.get('grupo', ''),
                    Paragraph(f'<a href="{usuario.get("link", "")}">{usuario.get("link", "")}</a>', self.styles['Normal'])
                ])
            
            table = Table(data, colWidths=[2.5*inch, 1.2*inch, 1.5*inch, 1.2*inch, 3*inch])
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495e')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ]))
            
            elements.append(table)
            
            # Gerar PDF
            doc.build(elements)
            buffer.seek(0)
            
            return buffer
            
        except Exception as e:
            print(f"❌ Erro ao gerar PDF simples: {e}")
            return None

    def gerar_pdf_amigavel(self, usuarios_data, escola_nome=None):
        """Alias para o método melhorado - mantém compatibilidade"""
        return self.gerar_pdf_usuarios(usuarios_data, escola_nome)