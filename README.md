# WhatsApp Evolution API Integration for Odoo 18

## Descripción

Este módulo integra Odoo 18 con la API Evolution para permitir el envío de mensajes de WhatsApp directamente desde la plataforma Odoo. Utilizando la API oficial de WhatsApp Web proporcionada por Evolution, las empresas pueden enviar mensajes a sus contactos usando la interfaz oficial de WhatsApp Web.

## Características Principales

- ✅ Integración perfecta de mensajería WhatsApp usando Evolution API
- ✅ Envío de mensajes a contactos directamente desde Odoo
- ✅ Registro automático y configuración de instancias Evolution API en Odoo
- ✅ Gestión fácil de la conexión a Evolution API desde la configuración de la empresa
- ✅ Interfaz amigable para enviar mensajes sin salir de Odoo
- ✅ Soporte para archivos adjuntos (imágenes, videos, documentos, audio)
- ✅ Webhooks para recibir actualizaciones en tiempo real
- ✅ Sistema de notificaciones integrado
- ✅ Historial completo de mensajes enviados
- ✅ Validación de configuración y pruebas de conexión

## Requisitos

- Odoo 18.0 o superior
- Python 3.8+
- Acceso a Evolution API
- Token de autenticación válido

## Instalación

1. **Descargar el módulo** en la carpeta `mnt/extra-addons` de Odoo
2. **Actualizar la lista de aplicaciones** en Odoo
3. **Instalar el módulo** "Integration WhatsApp Evolution API - Base"
4. **Configurar la empresa** con los datos de Evolution API

## Configuración

### 1. Configuración de la Empresa

1. Ir a **Configuración > Empresas**
2. Seleccionar la empresa deseada
3. Ir a la pestaña **"WhatsApp Evolution API"**
4. Completar los campos:
   - **URL da API Evolution**: URL base de la API (ej: https://api.evolution.com)
   - **Token Global da API Evolution**: Token de autenticación
   - **Instância da API Evolution**: ID de la instancia

### 2. Validar Configuración

1. Hacer clic en **"Validar Configuración"** para verificar que todos los campos estén completos
2. Hacer clic en **"Testar Conexão"** para probar la conexión con la API

### 3. Crear Cuenta WhatsApp

1. Ir a **WhatsApp Evolution > Contas WhatsApp**
2. Crear una nueva cuenta
3. Seleccionar la empresa configurada
4. Hacer clic en **"Criar Instância"** para crear una nueva instancia en Evolution API

## Uso

### Enviar Mensaje WhatsApp

1. **Desde un Contacto**:
   - Ir a **Contatos** y seleccionar un contacto
   - Hacer clic en **"Enviar Mensagem WhatsApp"**
   - Escribir el mensaje y enviar

2. **Desde el Menú Principal**:
   - Ir a **WhatsApp Evolution > Enviar Mensagem**
   - Seleccionar el contacto
   - Escribir el mensaje
   - Añadir archivos adjuntos si es necesario
   - Hacer clic en **"Enviar Mensagem"**

### Gestión de Cuentas

- **Crear Instância**: Crea una nueva instancia en Evolution API
- **Conectar**: Conecta a una instancia existente
- **Reiniciar**: Reinicia la instancia
- **Atualizar Status**: Obtiene el estado actual de la conexión
- **Logout**: Desconecta de la instancia
- **Deletar Instância**: Elimina la instancia de Evolution API

## Estructura del Módulo

```
blue_whatsapp_evolution/
├── __init__.py
├── __manifest__.py
├── README.md
├── controllers/
│   ├── __init__.py
│   └── main.py
├── data/
│   └── demo_data.xml
├── models/
│   ├── __init__.py
│   ├── api_response.py
│   ├── blue_whatsapp_message.py
│   ├── crm_lead.py
│   ├── res_company.py
│   ├── res_partner.py
│   └── whatsapp_account.py
├── security/
│   └── ir.model.access.csv
├── static/
│   └── description/
│       └── icon.png
├── views/
│   ├── company_whatsapp_integration_views.xml
│   ├── crm_lead_views.xml
│   ├── menu.xml
│   ├── res_partner_views.xml
│   ├── view_api_response_form.xml
│   └── view_blue_whatsapp_account.xml
└── wizard/
    ├── __init__.py
    ├── whatsapp_send_message.py
    ├── whatsapp_send_message_crm.py
    └── whatsapp_send_message_views.xml
```

## Modelos Principales

### `blue.whatsapp.account`
Gestiona las cuentas de WhatsApp Evolution, incluyendo:
- Configuración de la instancia
- Estado de la conexión
- Historial de operaciones

### `whatsapp.send.message`
Wizard para enviar mensajes de WhatsApp con:
- Selección de contactos
- Composición de mensajes
- Soporte para archivos adjuntos

### `blue.whatsapp.message`
Registra todos los mensajes enviados con:
- Estado del envío
- Información del destinatario
- Timestamp de envío

## Webhooks

El módulo incluye endpoints para recibir webhooks de Evolution API:

- **`/evolution/webhook`**: Recibe eventos de la API
- **`/evolution/test_connection`**: Prueba la conectividad
- **`/evolution/health`**: Estado de salud del sistema

## Eventos Soportados

- `application.startup`: Inicio de la aplicación
- `qrcode.updated`: Actualización del código QR
- `connection.update`: Cambios en el estado de conexión
- `messages.upsert`: Nuevos mensajes o actualizaciones
- `messages.update`: Actualización de mensajes existentes
- `messages.delete`: Eliminación de mensajes
- `new.jwt`: Nuevos tokens JWT

## Solución de Problemas

### Error de Conexión
1. Verificar que la URL de la API sea correcta
2. Confirmar que el token sea válido
3. Verificar que la instancia exista

### Mensajes No Enviados
1. Revisar el estado de la instancia
2. Verificar que el número de teléfono sea válido
3. Comprobar los logs del sistema

### Problemas de Webhook
1. Verificar que la URL del webhook sea accesible
2. Confirmar que el modelo `blue.whatsapp.account` exista
3. Revisar los permisos de acceso

## Logs y Monitoreo

El módulo registra todas las operaciones importantes en los logs de Odoo:
- Creación/eliminación de instancias
- Envío de mensajes
- Errores de conexión
- Eventos de webhook

## Soporte

Para soporte técnico o preguntas sobre el módulo:
- **Autor**: Diego Santos <diego.blueconnect@gmail.com>
- **Empresa**: Conexão Azul Digital Ltda
- **Website**: https://www.conexaoazul.com

## Licencia

Este módulo está licenciado bajo AGPL-3. Puedes modificarlo bajo los términos de la licencia GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3), Versión 3.

## Changelog

### Versión 18.0.1.0.0
- ✅ Compatibilidad completa con Odoo 18
- ✅ Mejoras en la interfaz de usuario
- ✅ Sistema de notificaciones integrado
- ✅ Validación mejorada de configuración
- ✅ Soporte para archivos adjuntos
- ✅ Webhooks robustos
- ✅ Logging mejorado
- ✅ Datos de demostración incluidos

---

**Nota**: Este módulo requiere una suscripción válida a Evolution API para funcionar correctamente.
