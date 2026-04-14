const express = require('express');
const { Client, LocalAuth } = require('whatsapp-web.js');
const qrcode = require('qrcode-terminal');
const axios = require('axios');
const cors = require('cors');

const app = express();
const PORT = 3001;

// Configuração CORS mais permissiva
app.use(cors({
    origin: ['http://localhost:5000', 'http://127.0.0.1:5000', 'http://37.60.234.97:5000'],
    methods: ['GET', 'POST', 'PUT', 'DELETE'],
    credentials: true
}));

app.use(express.json());

// Estado do serviço
let whatsappClient = null;
let isConnected = false;
let qrCode = null;
let status = 'disconnected';
let qrCodeTimestamp = null;

// Configuração - ajuste para sua VPS
const FLASK_API_URL = 'http://127.0.0.1:5000';

// Inicializar cliente WhatsApp
function initializeWhatsApp() {
    console.log('🔄 Inicializando cliente WhatsApp...');
    
    try {
        // Limpeza completa do estado
        if (whatsappClient) {
            try {
                whatsappClient.removeAllListeners();
                whatsappClient.destroy().catch(() => {});
            } catch (e) {
                console.log('⚠️ Erro ao limpar cliente anterior:', e.message);
            }
        }
        
        whatsappClient = null;
        isConnected = false;
        qrCode = null;
        qrCodeTimestamp = null;
        status = 'connecting';

        whatsappClient = new Client({
            authStrategy: new LocalAuth({
                clientId: "whatsapp-bot",
                dataPath: "./.wwebjs_auth"
            }),
            puppeteer: {
                headless: true,
                executablePath: '/usr/bin/chromium',
                args: [
                    '--no-sandbox',
                    '--disable-setuid-sandbox', 
                    '--disable-dev-shm-usage',
                    '--disable-accelerated-2d-canvas',
                    '--no-first-run',
                    '--no-zygote', 
                    '--disable-gpu',
                    '--disable-web-security',
                    '--disable-features=site-per-process',
                    '--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36'
                ]
            },
            takeoverOnConflict: false,
            restartOnAuthFail: false
        });

        // Gerar QR Code
        whatsappClient.on('qr', (qr) => {
            console.log('📱 QR Code recebido...');
            
            qrCode = qr;
            qrCodeTimestamp = new Date().toISOString();
            status = 'qr_waiting';
            isConnected = false;
            
            console.log('✅ QR Code armazenado (tamanho):', qr.length, 'caracteres');
            
            // Exibir QR no terminal
            console.log('📱 QR Code no terminal:');
            qrcode.generate(qr, { small: true });
            
            // Notificar Flask
            notifyFlask('qr_ready', { 
                qr_code: qr,
                timestamp: qrCodeTimestamp 
            });
        });

        // Cliente pronto
        whatsappClient.on('ready', () => {
            console.log('✅ WhatsApp conectado e pronto!');
            isConnected = true;
            status = 'connected';
            qrCode = null;
            qrCodeTimestamp = null;
            
            notifyFlask('connected', { status: 'connected' });
        });

        // Erro de autenticação
        whatsappClient.on('auth_failure', (message) => {
            console.error('❌ Falha na autenticação:', message);
            status = 'auth_failure';
            isConnected = false;
            qrCode = null;
            qrCodeTimestamp = null;
            
            notifyFlask('auth_failure', { message: message });
        });

        // Desconectado
        whatsappClient.on('disconnected', (reason) => {
            console.log('🔌 WhatsApp desconectado:', reason);
            isConnected = false;
            status = 'disconnected';
            qrCode = null;
            qrCodeTimestamp = null;
            
            notifyFlask('disconnected', { reason: reason });
        });

        // Erro geral
        whatsappClient.on('error', (error) => {
            console.error('❌ Erro no cliente WhatsApp:', error);
            status = 'error';
            isConnected = false;
            qrCode = null;
            qrCodeTimestamp = null;
            
            notifyFlask('error', { error: error.message });
        });

        // Mensagem recebida (opcional - para logs)
        whatsappClient.on('message', async (message) => {
            // Apenas log, não responde automaticamente
            console.log('📨 Mensagem recebida:', {
                from: message.from,
                body: message.body,
                type: message.type
            });
        });

        // Inicializar cliente
        whatsappClient.initialize().catch(error => {
            console.error('❌ Erro ao inicializar WhatsApp:', error);
            status = 'initialization_error';
            isConnected = false;
            qrCode = null;
            qrCodeTimestamp = null;
            
            notifyFlask('initialization_error', { error: error.message });
        });
        
    } catch (error) {
        console.error('❌ Erro crítico ao inicializar WhatsApp:', error);
        status = 'critical_error';
        isConnected = false;
        qrCode = null;
        qrCodeTimestamp = null;
        
        notifyFlask('critical_error', { error: error.message });
    }
}

// Função para notificar Flask
async function notifyFlask(event, data) {
    try {
        const response = await axios.post(`${FLASK_API_URL}/api/whatsapp/webhook`, {
            event: event,
            data: data,
            timestamp: new Date().toISOString()
        }, {
            timeout: 5000
        });
        
        console.log(`✅ Evento ${event} notificado para Flask`);
        return response.data;
    } catch (error) {
        if (error.code === 'ECONNREFUSED') {
            console.error('❌ Flask não está rodando ou porta incorreta');
        } else {
            console.error('❌ Erro ao notificar Flask:', error.message);
        }
        return null;
    }
}

// =============================================================================
// ROTAS DA API
// =============================================================================

// Status do serviço
app.get('/api/status', (req, res) => {
    console.log('📊 Status solicitado - QR:', !!qrCode, 'Status:', status);
    
    res.json({
        status: status,
        isConnected: isConnected,
        hasQrCode: !!qrCode,
        qrCodeTimestamp: qrCodeTimestamp,
        service_online: true,
        success: true,
        timestamp: new Date().toISOString()
    });
});

// Obter QR Code
app.get('/api/qr', (req, res) => {
    console.log('📱 Endpoint /api/qr chamado');
    
    if (qrCode && (status === 'qr_waiting' || status === 'connecting')) {
        console.log('✅ Enviando QR Code para interface');
        
        res.json({
            success: true,
            qr_code: qrCode,
            status: status,
            timestamp: qrCodeTimestamp,
            message: 'QR Code disponível para escaneamento'
        });
    } else {
        console.log('❌ QR Code não disponível. Status:', status);
        
        res.status(404).json({
            success: false, 
            message: 'QR Code não disponível no momento',
            status: status,
            timestamp: new Date().toISOString()
        });
    }
});

// Enviar mensagem
app.post('/api/send-message', async (req, res) => {
    if (!whatsappClient || !isConnected || status !== 'connected') {
        return res.status(400).json({
            success: false,
            error: 'WhatsApp não está conectado ou pronto'
        });
    }

    try {
        const { phone, message } = req.body;
        
        if (!phone || !message) {
            return res.status(400).json({
                success: false,
                error: 'Telefone e mensagem são obrigatórios'
            });
        }

        // Limpar e formatar telefone
        const phoneClean = phone.replace(/\D/g, '');
        const formattedPhone = phoneClean + '@c.us';
        
        console.log(`📤 Tentando enviar mensagem para: ${phoneClean}`);
        
        // Verificar se número está registrado no WhatsApp
        const isRegistered = await whatsappClient.isRegisteredUser(formattedPhone);
        
        if (!isRegistered) {
            console.log(`❌ Número ${phoneClean} não registrado no WhatsApp`);
            return res.status(400).json({
                success: false,
                error: 'Número não está registrado no WhatsApp'
            });
        }

        console.log(`✅ Número ${phoneClean} verificado, enviando mensagem...`);
        const response = await whatsappClient.sendMessage(formattedPhone, message);
        
        console.log(`✅ Mensagem enviada com sucesso para ${phoneClean}`);
        
        res.json({
            success: true,
            messageId: response.id._serialized,
            timestamp: new Date().toISOString(),
            phone: phoneClean
        });

    } catch (error) {
        console.error('❌ Erro ao enviar mensagem:', error);
        
        res.status(500).json({
            success: false,
            error: error.message
        });
    }
});

// Enviar mensagem de teste (compatibilidade)
app.post('/api/send-test', async (req, res) => {
    if (!whatsappClient || !isConnected || status !== 'connected') {
        return res.status(400).json({
            success: false,
            error: 'WhatsApp não está conectado ou pronto'
        });
    }

    try {
        const { phone, message } = req.body;
        
        if (!phone || !message) {
            return res.status(400).json({
                success: false,
                error: 'Telefone e mensagem são obrigatórios'
            });
        }

        // Limpar e formatar telefone
        const phoneClean = phone.replace(/\D/g, '');
        const formattedPhone = phoneClean + '@c.us';
        
        console.log(`🧪 Envio de teste para: ${phoneClean}`);
        
        // Verificar se número está registrado no WhatsApp
        const isRegistered = await whatsappClient.isRegisteredUser(formattedPhone);
        
        if (!isRegistered) {
            return res.status(400).json({
                success: false,
                error: 'Número não está registrado no WhatsApp'
            });
        }

        const response = await whatsappClient.sendMessage(formattedPhone, message);
        
        res.json({
            success: true,
            messageId: response.id._serialized,
            timestamp: new Date().toISOString(),
            phone: phoneClean,
            message: 'Mensagem de teste enviada com sucesso'
        });

    } catch (error) {
        console.error('❌ Erro ao enviar mensagem de teste:', error);
        
        res.status(500).json({
            success: false,
            error: error.message
        });
    }
});

// Reiniciar serviço
app.post('/api/restart', async (req, res) => {
    try {
        console.log('🔄 Reiniciando serviço WhatsApp...');
        
        if (whatsappClient) {
            try {
                await whatsappClient.destroy();
            } catch (error) {
                console.log('⚠️ Erro ao destruir cliente:', error.message);
            }
        }
        
        // Limpar estado
        whatsappClient = null;
        isConnected = false;
        status = 'disconnected';
        qrCode = null;
        qrCodeTimestamp = null;
        
        // Reiniciar após breve delay
        setTimeout(() => {
            initializeWhatsApp();
        }, 2000);
        
        res.json({
            success: true,
            message: 'Serviço WhatsApp reiniciando...'
        });
    } catch (error) {
        res.status(500).json({
            success: false,
            error: error.message
        });
    }
});

// Parar serviço
app.post('/api/stop', async (req, res) => {
    try {
        console.log('🛑 Parando serviço WhatsApp...');
        
        if (whatsappClient) {
            try {
                await whatsappClient.destroy();
            } catch (error) {
                console.log('⚠️ Erro ao destruir cliente:', error.message);
            }
        }
        
        whatsappClient = null;
        isConnected = false;
        status = 'disconnected';
        qrCode = null;
        qrCodeTimestamp = null;
        
        res.json({
            success: true,
            message: 'WhatsApp parado'
        });
    } catch (error) {
        console.error('❌ Erro ao parar WhatsApp:', error);
        res.status(500).json({
            success: false,
            error: error.message
        });
    }
});

// Limpar sessão manualmente
app.post('/api/clear-session', (req, res) => {
    try {
        const fs = require('fs');
        const path = require('path');
        
        const sessionPath = path.join(__dirname, '.wwebjs_auth');
        
        if (fs.existsSync(sessionPath)) {
            fs.rmSync(sessionPath, { recursive: true, force: true });
            console.log('✅ Sessão removida manualmente');
        }
        
        // Limpar estado
        whatsappClient = null;
        isConnected = false;
        status = 'disconnected';
        qrCode = null;
        qrCodeTimestamp = null;
        
        res.json({
            success: true,
            message: 'Sessão limpa manualmente'
        });
    } catch (error) {
        console.error('❌ Erro ao limpar sessão:', error);
        res.status(500).json({
            success: false,
            error: error.message
        });
    }
});

// Iniciar serviço
app.post('/api/start', (req, res) => {
    try {
        if (!whatsappClient || status === 'disconnected') {
            initializeWhatsApp();
            res.json({
                success: true,
                message: 'Serviço WhatsApp iniciando...'
            });
        } else {
            res.json({
                success: false,
                message: 'Serviço já está em execução'
            });
        }
    } catch (error) {
        res.status(500).json({
            success: false,
            error: error.message
        });
    }
});

// Health check
app.get('/api/health', (req, res) => {
    res.json({
        status: 'ok',
        service: 'whatsapp-webjs',
        port: PORT,
        whatsapp_status: status,
        connected: isConnected,
        timestamp: new Date().toISOString()
    });
});

// Informações do serviço
app.get('/api/info', (req, res) => {
    res.json({
        service: 'WhatsApp WebJS Integration',
        version: '2.0.0',
        integration: 'Wireless Manager Flask',
        flask_url: FLASK_API_URL,
        endpoints: {
            status: '/api/status',
            qr: '/api/qr',
            health: '/api/health',
            send_message: '/api/send-message',
            send_test: '/api/send-test',
            restart: '/api/restart',
            stop: '/api/stop',
            start: '/api/start',
            clear_session: '/api/clear-session',
            info: '/api/info'
        }
    });
});

// Rota raiz
app.get('/', (req, res) => {
    res.json({
        message: 'WhatsApp WebJS Service - Wireless Manager Integration',
        version: '2.0.0',
        status: 'online',
        endpoints: {
            status: '/api/status',
            qr: '/api/qr',
            health: '/api/health',
            send_message: '/api/send-message',
            restart: '/api/restart',
            stop: '/api/stop',
            start: '/api/start',
            clear_session: '/api/clear-session',
            info: '/api/info'
        }
    });
});

// =============================================================================
// INICIALIZAÇÃO
// =============================================================================

app.listen(PORT, '0.0.0.0', () => {
    console.log('=' .repeat(70));
    console.log('🚀 SERVIÇO WHATSAPP - WIRELESS MANAGER INTEGRATION');
    console.log('=' .repeat(70));
    console.log(`📡 Porta: ${PORT}`);
    console.log(`🌐 URL: http://37.60.234.97:${PORT}`);
    console.log(`🔗 Flask API: ${FLASK_API_URL}`);
    console.log('');
    console.log('🔍 Endpoints disponíveis:');
    console.log(`   📊 Status: http://37.60.234.97:${PORT}/api/status`);
    console.log(`   📱 QR Code: http://37.60.234.97:${PORT}/api/qr`);
    console.log(`   📤 Enviar: http://37.60.234.97:${PORT}/api/send-message`);
    console.log(`   ❤️ Health: http://37.60.234.97:${PORT}/api/health`);
    console.log(`   ℹ️ Info: http://37.60.234.97:${PORT}/api/info`);
    console.log('=' .repeat(70));
    console.log('');
    
    // Inicializar WhatsApp
    console.log('🔄 Iniciando cliente WhatsApp...');
    initializeWhatsApp();
});

// Tratamento de erros não capturados
process.on('unhandledRejection', (reason, promise) => {
    console.error('❌ Rejeição não tratada em:', promise, 'motivo:', reason);
});

process.on('uncaughtException', (error) => {
    console.error('❌ Exceção não capturada:', error);
});