# -*- coding: utf-8 -*-
#############################################################################
#
#    BlueConnect Solutions Ltda.
#
#    Copyright (C) 2024-TODAY BlueConnect Solutions (<https://www.conexaoazul.com>)
#    Author: Diego Santos (diego.blueconenct@gmail.com)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
#############################################################################

import logging
import mimetypes
import secrets
import string
from datetime import timedelta
import requests
import json

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import plaintext2html

_logger = logging.getLogger(__name__)


class WhatsAppAccount(models.Model):
    _name = 'blue.whatsapp.account'
    _description = 'WhatsApp Evolution Instancia'
    _rec_name = 'name'

    name = fields.Char(string="Name", tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    allowed_company_ids = fields.Many2many(
        comodel_name='res.company', string="Allowed Company",
        default=lambda self: self.env.company)
    company_id = fields.Many2one('res.company', string="Empresa", default=lambda self: self.env.company)
    evolution_api_url = fields.Char(
        string="URL da API Evolution",
        readonly=True,
        help="URL base da API Evolution para integração, herdada da empresa."
    )
    evolution_global_token = fields.Char(
        string="Token Global da API Evolution",
        readonly=True,
        help="Token global da API Evolution, herdado da empresa."
    )
    evolution_instance_id = fields.Char(
        string="ID da Instância Evolution", 
        readonly=True, 
        copy=False, 
        help="Identificador único da instância criada na API Evolution."
    )
    evolution_instance_status = fields.Selection([
        ('stopped', 'Parada'),
        ('running', 'Em Execução'),
        ('restarting', 'Reiniciando'),
        ('error', 'Erro'),
    ], 
        string="Status da Instância", 
        readonly=True, 
        copy=False, 
        default='stopped',
        help="Estado atual da instância na API Evolution."
    )
    evolution_last_connection = fields.Datetime(
        string="Última Conexão", 
        readonly=True, 
        copy=False,
        help="Data e hora da última conexão bem-sucedida com a instância da API Evolution."
    )
    evolution_restart_count = fields.Integer(
        string="Contador de Mensagens Enviadas", 
        readonly=True, 
        default=0,
        help="Número de vezes que foi enviado mensagem por essa instância."
    )
    evolution_error_count = fields.Integer(
        string="Contador de Erros",
        readonly=True,
        default=0,
        help="Número de erros encontrados durante a operação."
    )

    @api.onchange('company_id')
    def _onchange_company_id(self):
        """Actualiza los campos de la API cuando cambia la empresa"""
        if self.company_id:
            self.evolution_api_url = self.company_id.evolution_api_url
            self.evolution_global_token = self.company_id.evolution_global_token
            self.evolution_instance_id = self.company_id.evolution_api_instance

    @api.model
    def create(self, vals):
        """Sobrescribe create para sincronizar datos de la empresa"""
        if 'company_id' in vals and vals['company_id']:
            company = self.env['res.company'].browse(vals['company_id'])
            if company.evolution_api_url:
                vals['evolution_api_url'] = company.evolution_api_url
            if company.evolution_global_token:
                vals['evolution_global_token'] = company.evolution_global_token
            if company.evolution_api_instance:
                vals['evolution_instance_id'] = company.evolution_api_instance
        return super().create(vals)

    def write(self, vals):
        """Sobrescribe write para sincronizar datos de la empresa"""
        if 'company_id' in vals and vals['company_id']:
            company = self.env['res.company'].browse(vals['company_id'])
            if company.evolution_api_url:
                vals['evolution_api_url'] = company.evolution_api_url
            if company.evolution_global_token:
                vals['evolution_global_token'] = company.evolution_global_token
            if company.evolution_api_instance:
                vals['evolution_instance_id'] = company.evolution_api_instance
        return super().write(vals)

    def action_sync_company_data(self):
        """Sincroniza manualmente los datos de la empresa"""
        self.ensure_one()
        if self.company_id:
            self.evolution_api_url = self.company_id.evolution_api_url
            self.evolution_global_token = self.company_id.evolution_global_token
            self.evolution_instance_id = self.company_id.evolution_api_instance
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Sincronização'),
                    'message': _('Dados da empresa sincronizados com sucesso!'),
                    'type': 'success',
                }
            }

    def action_sync_evolution_instance(self):
        """Sincroniza la instancia real desde Evolution API"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        try:
            # Buscar instâncias disponíveis
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            url = f"{self.company_id.evolution_api_url.rstrip('/')}/instance/fetchInstances"
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code == 200:
                instances_data = response.json()
                
                # Buscar instâncias em diferentes formatos
                available_instances = []
                if isinstance(instances_data, dict):
                    for key in ['response', 'instances', 'data', 'result']:
                        if key in instances_data:
                            available_instances = instances_data[key]
                            break
                elif isinstance(instances_data, list):
                    available_instances = instances_data
                
                if available_instances:
                    # Procurar pela instância que corresponde ao token da empresa
                    target_token = self.company_id.evolution_api_instance
                    found_instance = None
                    
                    for inst in available_instances:
                        if isinstance(inst, dict):
                            instance_token = inst.get('token')
                            if instance_token == target_token:
                                found_instance = inst
                                break
                    
                    if found_instance:
                        # Atualizar com os dados reais da instância
                        self.evolution_instance_id = found_instance.get('id') or found_instance.get('_id')
                        self.evolution_instance_status = 'running' if found_instance.get('connectionStatus') == 'open' else 'stopped'
                        self.evolution_last_connection = fields.Datetime.now()
                        
                        return {
                            'type': 'ir.actions.client',
                            'tag': 'display_notification',
                            'params': {
                                'title': _('Sincronização'),
                                'message': _('✅ Instância sincronizada com sucesso!\n\nID: %s\nStatus: %s') % (
                                    self.evolution_instance_id, 
                                    self.evolution_instance_status
                                ),
                                'type': 'success',
                            }
                        }
                    else:
                        raise UserError(_("❌ Instância com token '%s' não encontrada no servidor") % target_token)
                else:
                    raise UserError(_("❌ Nenhuma instância encontrada no servidor"))
            else:
                raise UserError(_("❌ Erro ao buscar instâncias: Status %s") % response.status_code)
                
        except Exception as e:
            _logger.error("Erro ao sincronizar instância: %s", str(e))
            raise UserError(_("❌ Erro ao sincronizar instância: %s") % str(e))

    def action_debug_list_instances(self):
        """Método de debug para listar todas las instancias disponibles"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        try:
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            url = f"{self.company_id.evolution_api_url.rstrip('/')}/instance/fetchInstances"
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code == 200:
                instances_data = response.json()
                
                # Buscar instâncias em diferentes formatos
                available_instances = []
                if isinstance(instances_data, dict):
                    for key in ['response', 'instances', 'data', 'result']:
                        if key in instances_data:
                            available_instances = instances_data[key]
                            break
                elif isinstance(instances_data, list):
                    available_instances = instances_data
                
                if available_instances:
                    debug_info = "=== INSTÂNCIAS DISPONÍVEIS ===\n\n"
                    
                    for i, inst in enumerate(available_instances):
                        if isinstance(inst, dict):
                            debug_info += f"Instância {i+1}:\n"
                            debug_info += f"  ID: {inst.get('id', 'N/A')}\n"
                            debug_info += f"  _id: {inst.get('_id', 'N/A')}\n"
                            debug_info += f"  Token: {inst.get('token', 'N/A')}\n"
                            debug_info += f"  Nome: {inst.get('name', 'N/A')}\n"
                            debug_info += f"  Status: {inst.get('connectionStatus', 'N/A')}\n"
                            debug_info += f"  Número: {inst.get('number', 'N/A')}\n"
                            debug_info += "  " + "="*50 + "\n\n"
                    
                    # Crear registro temporal con la información de debug
                    response_record = self.env['api.response'].create({
                        'response': debug_info
                    })
                    
                    return {
                        'name': _('Debug - Instâncias Disponíveis'),
                        'type': 'ir.actions.act_window',
                        'res_model': 'api.response',
                        'view_mode': 'form',
                        'view_id': False,
                        'res_id': response_record.id,
                        'target': 'new',
                    }
                else:
                    raise UserError(_("❌ Nenhuma instância encontrada no servidor"))
            else:
                raise UserError(_("❌ Erro ao buscar instâncias: Status %s") % response.status_code)
                
        except Exception as e:
            _logger.error("Erro ao listar instâncias: %s", str(e))
            raise UserError(_("❌ Erro ao listar instâncias: %s") % str(e))

    def action_test_endpoints(self):
        """Método de prueba para verificar diferentes formatos de endpoint"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        if not self.evolution_instance_id:
            raise UserError(_("❌ A instância não foi sincronizada. Use 'Sincronizar Instância' primeiro."))
        
        try:
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            base_url = self.company_id.evolution_api_url.rstrip('/')
            instance_id = self.evolution_instance_id
            
            # Diferentes formatos de endpoint para probar
            test_endpoints = [
                f"{base_url}/message/sendText/{instance_id}",
                f"{base_url}/message/sendText",
                f"{base_url}/instance/{instance_id}/message/sendText",
                f"{base_url}/instance/message/sendText/{instance_id}",
                f"{base_url}/chat/sendText/{instance_id}",
                f"{base_url}/chat/sendText",
            ]
            
            debug_info = "=== TESTE DE ENDPOINTS ===\n\n"
            debug_info += f"URL Base: {base_url}\n"
            debug_info += f"ID da Instância: {instance_id}\n"
            debug_info += f"Token: {self.company_id.evolution_global_token[:10]}...\n\n"
            
            for i, endpoint in enumerate(test_endpoints, 1):
                debug_info += f"Teste {i}: {endpoint}\n"
                
                try:
                    # Hacer una petición GET simple para ver si el endpoint existe
                    response = requests.get(endpoint, headers=headers, timeout=10)
                    debug_info += f"  Status: {response.status_code}\n"
                    
                    if response.status_code == 200:
                        debug_info += f"  ✅ ENDPOINT FUNCIONA!\n"
                    elif response.status_code == 404:
                        debug_info += f"  ❌ Endpoint não encontrado\n"
                    elif response.status_code == 401:
                        debug_info += f"  ❌ Não autorizado\n"
                    elif response.status_code == 405:
                        debug_info += f"  ⚠️  Método não permitido (GET)\n"
                    else:
                        debug_info += f"  ❓ Status inesperado\n"
                        
                except Exception as e:
                    debug_info += f"  ❌ Erro: {str(e)}\n"
                
                debug_info += "  " + "-"*50 + "\n\n"
            
            # Crear registro temporal con la información de debug
            response_record = self.env['api.response'].create({
                'response': debug_info
            })
            
            return {
                'name': _('Teste de Endpoints'),
                'type': 'ir.actions.act_window',
                'res_model': 'api.response',
                'view_mode': 'form',
                'view_id': False,
                'res_id': response_record.id,
                'target': 'new',
            }
                
        except Exception as e:
            _logger.error("Erro ao testar endpoints: %s", str(e))
            raise UserError(_("❌ Erro ao testar endpoints: %s") % str(e))

    def action_test_webhook_endpoints(self):
        """Método de prueba para verificar el patrón correcto de webhook"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        try:
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            base_url = self.company_id.evolution_api_url.rstrip('/')
            
            # Obtener el nombre de la instancia
            instance_name = self._get_instance_name()
            if not instance_name:
                raise UserError(_("❌ Não foi possível obter o nome da instância"))
            
            # Diferentes patrones de webhook para probar
            test_endpoints = [
                f"{base_url}/webhook/{instance_name}",
                f"{base_url}/webhook/{instance_name.lower()}",
                f"{base_url}/webhook/{instance_name.replace('_', '-')}",
                f"{base_url}/webhook/{instance_name.replace('_', '')}",
                f"{base_url}/chatwoot/webhook/{instance_name}",
                f"{base_url}/chatwoot/webhook/{instance_name.lower()}",
            ]
            
            debug_info = "=== TESTE DE WEBHOOK ENDPOINTS ===\n\n"
            debug_info += f"URL Base: {base_url}\n"
            debug_info += f"Nome da Instância: {instance_name}\n"
            debug_info += f"Token: {self.company_id.evolution_global_token[:10]}...\n\n"
            
            for i, endpoint in enumerate(test_endpoints, 1):
                debug_info += f"Teste {i}: {endpoint}\n"
                
                try:
                    # Hacer una petición POST simple para ver si el endpoint existe
                    test_payload = {
                        "type": "test",
                        "data": {"message": "test"}
                    }
                    
                    response = requests.post(endpoint, headers=headers, json=test_payload, timeout=10)
                    debug_info += f"  Status: {response.status_code}\n"
                    
                    if response.status_code == 200:
                        debug_info += f"  ✅ WEBHOOK FUNCIONA!\n"
                    elif response.status_code == 404:
                        debug_info += f"  ❌ Webhook não encontrado\n"
                    elif response.status_code == 401:
                        debug_info += f"  ❌ Não autorizado\n"
                    elif response.status_code == 405:
                        debug_info += f"  ⚠️  Método não permitido\n"
                    else:
                        debug_info += f"  ❓ Status inesperado\n"
                        
                except Exception as e:
                    debug_info += f"  ❌ Erro: {str(e)}\n"
                
                debug_info += "  " + "-"*50 + "\n\n"
            
            # Crear registro temporal con la información de debug
            response_record = self.env['api.response'].create({
                'response': debug_info
            })
            
            return {
                'name': _('Teste de Webhook Endpoints'),
                'type': 'ir.actions.act_window',
                'res_model': 'api.response',
                'view_mode': 'form',
                'view_id': False,
                'res_id': response_record.id,
                'target': 'new',
            }
                
        except Exception as e:
            _logger.error("Erro ao testar webhook endpoints: %s", str(e))
            raise UserError(_("❌ Erro ao testar webhook endpoints: %s") % str(e))

    def action_explore_all_endpoints(self):
        """Método para explorar TODOS los endpoints posibles de Evolution API"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        try:
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            base_url = self.company_id.evolution_api_url.rstrip('/')
            instance_name = self._get_instance_name()
            instance_id = self.evolution_instance_id
            
            # Lista completa de endpoints a probar
            all_endpoints = [
                # Endpoints básicos
                f"{base_url}/",
                f"{base_url}/health",
                f"{base_url}/status",
                
                # Endpoints de instancia
                f"{base_url}/instance",
                f"{base_url}/instance/",
                f"{base_url}/instance/{instance_id}",
                f"{base_url}/instance/{instance_name}",
                
                # Endpoints de mensajes
                f"{base_url}/message",
                f"{base_url}/message/",
                f"{base_url}/message/send",
                f"{base_url}/message/sendText",
                f"{base_url}/message/sendMedia",
                
                # Endpoints de chat
                f"{base_url}/chat",
                f"{base_url}/chat/",
                f"{base_url}/chat/send",
                f"{base_url}/chat/sendText",
                f"{base_url}/chat/sendMedia",
                
                # Endpoints de webhook
                f"{base_url}/webhook",
                f"{base_url}/webhook/",
                f"{base_url}/webhook/{instance_name}",
                f"{base_url}/webhook/{instance_id}",
                
                # Endpoints de chatwoot
                f"{base_url}/chatwoot",
                f"{base_url}/chatwoot/",
                f"{base_url}/chatwoot/webhook",
                f"{base_url}/chatwoot/webhook/",
                f"{base_url}/chatwoot/webhook/{instance_name}",
                f"{base_url}/chatwoot/webhook/{instance_id}",
                
                # Endpoints de API
                f"{base_url}/api",
                f"{base_url}/api/",
                f"{base_url}/api/message",
                f"{base_url}/api/instance",
                
                # Endpoints de v1 (versión)
                f"{base_url}/v1",
                f"{base_url}/v1/",
                f"{base_url}/v1/message",
                f"{base_url}/v1/instance",
                
                # Endpoints específicos de Evolution
                f"{base_url}/evolution",
                f"{base_url}/evolution/",
                f"{base_url}/evolution/message",
                f"{base_url}/evolution/instance",
            ]
            
            debug_info = "=== EXPLORAÇÃO COMPLETA DE ENDPOINTS ===\n\n"
            debug_info += f"URL Base: {base_url}\n"
            debug_info += f"Nome da Instância: {instance_name}\n"
            debug_info += f"ID da Instância: {instance_id}\n"
            debug_info += f"Token: {self.company_id.evolution_global_token[:10]}...\n\n"
            
            working_endpoints = []
            
            for i, endpoint in enumerate(all_endpoints, 1):
                debug_info += f"Teste {i:2d}: {endpoint}\n"
                
                try:
                    # Probar con GET primero
                    response = requests.get(endpoint, headers=headers, timeout=10)
                    status = response.status_code
                    method = "GET"
                    
                    # Si GET falla, probar con POST
                    if status == 404 or status == 405:
                        response = requests.post(endpoint, headers=headers, json={}, timeout=10)
                        status = response.status_code
                        method = "POST"
                    
                    debug_info += f"  Status: {status} ({method})\n"
                    
                    if status == 200:
                        debug_info += f"  ✅ ENDPOINT FUNCIONA!\n"
                        working_endpoints.append((endpoint, method, status))
                    elif status == 404:
                        debug_info += f"  ❌ Não encontrado\n"
                    elif status == 401:
                        debug_info += f"  ❌ Não autorizado\n"
                    elif status == 405:
                        debug_info += f"  ⚠️  Método não permitido\n"
                    elif status == 400:
                        debug_info += f"  ⚠️  Bad Request (endpoint existe!)\n"
                        working_endpoints.append((endpoint, method, status))
                    else:
                        debug_info += f"  ❓ Status: {status}\n"
                        
                except Exception as e:
                    debug_info += f"  ❌ Erro: {str(e)}\n"
                
                debug_info += "  " + "-"*50 + "\n\n"
            
            # Resumen de endpoints que funcionan
            if working_endpoints:
                debug_info += "=== ENDPOINTS QUE FUNCIONAM ===\n\n"
                for endpoint, method, status in working_endpoints:
                    debug_info += f"✅ {endpoint} ({method}) - Status: {status}\n"
            else:
                debug_info += "❌ Nenhum endpoint funcionou!\n"
            
            # Crear registro temporal con la información de debug
            response_record = self.env['api.response'].create({
                'response': debug_info
            })
            
            return {
                'name': _('Exploração Completa de Endpoints'),
                'type': 'ir.actions.act_window',
                'res_model': 'api.response',
                'view_mode': 'form',
                'view_id': False,
                'res_id': response_record.id,
                'target': 'new',
            }
                
        except Exception as e:
            _logger.error("Erro ao explorar endpoints: %s", str(e))
            raise UserError(_("❌ Erro ao explorar endpoints: %s") % str(e))

    def _evolution_api_request(self, endpoint, params):
        """Método centralizado para hacer peticiones a la API Evolution"""
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("Configuración de Evolution API incompleta en la empresa"))
        
        base_url = self.company_id.evolution_api_url
        headers = {
            'Authorization': f'Bearer {self.company_id.evolution_global_token}',
            'Content-Type': 'application/json',
        }
        url = f"{base_url.rstrip('/')}{endpoint}"
        
        try:
            response = requests.post(url, json=params, headers=headers, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            _logger.error("HTTPError: %s", e)
            self.evolution_error_count += 1
            raise UserError(_("Falha na comunicação com a Evolution API"))
        except requests.exceptions.RequestException as e:
            _logger.error("RequestException: %s", e)
            self.evolution_error_count += 1
            raise UserError(_("Erro de conexão com a Evolution API"))

    def create_evolution_instance(self):
        """Crea una nueva instancia en la API Evolution"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("Configuración de Evolution API incompleta"))
        
        try:
            response = self._evolution_api_request('create_instance', {})
            
            if response.get('instance_id'):
                self.evolution_instance_id = response['instance_id']
                self.evolution_instance_status = 'running'
                self.evolution_last_connection = fields.Datetime.now()
                self.evolution_restart_count = 0
                self.evolution_error_count = 0
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Sucesso'),
                        'message': _('Instância Evolution criada com sucesso'),
                        'type': 'success',
                    }
                }
            else:
                raise UserError(_("Falha ao criar instância no Evolution API"))
                
        except Exception as e:
            _logger.error("Error creating Evolution instance: %s", str(e))
            raise UserError(_("Erro ao criar instância: %s") % str(e))

    def connect_evolution_instance(self):
        """Conecta a una instancia existente"""
        self.ensure_one()
        
        if not self.evolution_instance_id:
            raise UserError(_("Nenhuma instância Evolution associada a esta conta"))
        
        try:
            response = self._evolution_api_request('connect_instance', {
                'instance_id': self.evolution_instance_id,
            })
            
            if response.get('status') == 'connected':
                self.evolution_last_connection = fields.Datetime.now()
                self.evolution_instance_status = 'running'
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Sucesso'),
                        'message': _('Conectado à instância Evolution'),
                        'type': 'success',
                    }
                }
            else:
                raise UserError(_("Falha ao conectar à instância Evolution"))
                
        except Exception as e:
            _logger.error("Error connecting to Evolution instance: %s", str(e))
            raise UserError(_("Erro ao conectar: %s") % str(e))

    def restart_evolution_instance(self):
        """Reinicia una instancia"""
        self.ensure_one()
        
        if not self.evolution_instance_id:
            raise UserError(_("Nenhuma instância Evolution associada a esta conta"))
        
        try:
            response = self._evolution_api_request('restart_instance', {
                'instance_id': self.evolution_instance_id,
            })
            
            if response.get('status') == 'restarting':
                self.evolution_instance_status = 'restarting'
                self.evolution_restart_count += 1
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Sucesso'),
                        'message': _('Instância Evolution reiniciando'),
                        'type': 'success',
                    }
                }
            else:
                raise UserError(_("Falha ao reiniciar a instância Evolution"))
                
        except Exception as e:
            _logger.error("Error restarting Evolution instance: %s", str(e))
            raise UserError(_("Erro ao reiniciar: %s") % str(e))

    def get_evolution_connection_status(self):
        """Obtiene el estado de la conexión"""
        self.ensure_one()
        
        if not self.evolution_instance_id:
            raise UserError(_("Nenhuma instância Evolution associada a esta conta"))
        
        try:
            response = self._evolution_api_request('connection_status', {
                'instance_id': self.evolution_instance_id,
            })
            
            status = response.get('status')
            if status:
                self.evolution_instance_status = status
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Status Atualizado'),
                        'message': _('Status da instância: %s') % status,
                        'type': 'info',
                    }
                }
            else:
                raise UserError(_("Falha ao obter o status da conexão da instância Evolution"))
                
        except Exception as e:
            _logger.error("Error getting connection status: %s", str(e))
            raise UserError(_("Erro ao obter status: %s") % str(e))

    def logout_evolution_instance(self):
        """Desconecta de una instancia"""
        self.ensure_one()
        
        if not self.evolution_instance_id:
            raise UserError(_("Nenhuma instância Evolution associada a esta conta"))
        
        try:
            response = self._evolution_api_request('logout_instance', {
                'instance_id': self.evolution_instance_id,
            })
            
            if response.get('status') == 'logged_out':
                self.evolution_instance_status = 'stopped'
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Sucesso'),
                        'message': _('Desconectado da instância Evolution'),
                        'type': 'success',
                    }
                }
            else:
                raise UserError(_("Falha ao desconectar da instância Evolution"))
                
        except Exception as e:
            _logger.error("Error logging out from Evolution instance: %s", str(e))
            raise UserError(_("Erro ao desconectar: %s") % str(e))

    def delete_evolution_instance(self):
        """Elimina una instancia"""
        self.ensure_one()
        
        if not self.evolution_instance_id:
            raise UserError(_("Nenhuma instância Evolution associada a esta conta"))
        
        try:
            response = self._evolution_api_request('delete_instance', {
                'instance_id': self.evolution_instance_id,
            })
            
            if response.get('status') == 'deleted':
                self.evolution_instance_id = False
                self.evolution_instance_status = 'stopped'
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Sucesso'),
                        'message': _('Instância Evolution deletada com sucesso'),
                        'type': 'success',
                    }
                }
            else:
                raise UserError(_("Falha ao deletar a instância Evolution"))
                
        except Exception as e:
            _logger.error("Error deleting Evolution instance: %s", str(e))
            raise UserError(_("Erro ao deletar: %s") % str(e))

    def fetch_evolution_instances(self):
        """Obtiene la lista de instancias disponibles"""
        try:
            response = self._evolution_api_request('fetch_instances', {})
            _logger.info("Fetched Evolution instances: %s", response)
            return response
        except Exception as e:
            _logger.error("Error fetching Evolution instances: %s", str(e))
            raise UserError(_("Erro ao buscar instâncias: %s") % str(e))

    def action_send_message_via_webhook(self, phone_number, message_text, media_url=None):
        """Método para enviar mensajes usando el endpoint nativo de Evolution API"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        if not self.evolution_instance_id:
            raise UserError(_("❌ A instância não foi sincronizada. Use 'Sincronizar Instância' primeiro."))
        
        try:
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            base_url = self.company_id.evolution_api_url.rstrip('/')
            
            # Obtener el nombre de la instancia desde la API
            instance_name = self._get_instance_name()
            if not instance_name:
                raise UserError(_("❌ Não foi possível obter o nome da instância"))
            
            # Usar el endpoint NATIVO que FUNCIONA: /message/sendText/{instance_name}
            if media_url:
                endpoint = f"{base_url}/message/sendMedia/{instance_name}"
                # Payload para media según el error que vimos
                payload = {
                    "number": phone_number,
                    "mediatype": "image",  # o "document", "audio", "video"
                    "media": media_url,
                    "caption": message_text
                }
            else:
                endpoint = f"{base_url}/message/sendText/{instance_name}"
                # Payload para texto que sabemos que funciona
                payload = {
                    "number": phone_number,
                    "text": message_text
                }
            
            _logger.info("Enviando mensaje via Evolution API Nativo: %s", endpoint)
            _logger.info("Payload: %s", payload)
            
            response = requests.post(endpoint, headers=headers, json=payload, timeout=30)
            
            if response.status_code == 200 or response.status_code == 201:
                result = response.json()
                _logger.info("Mensagem enviada com sucesso: %s", result)
                return result
            elif response.status_code == 400:
                # 400 significa que el endpoint existe pero el payload es incorrecto
                error_msg = f"Endpoint correto mas payload inválido (400): {response.text}"
                _logger.error(error_msg)
                raise UserError(f"❌ {error_msg}")
            else:
                error_msg = f"Erro HTTP {response.status_code}: {response.text}"
                _logger.error(error_msg)
                raise UserError(f"❌ {error_msg}")
                
        except Exception as e:
            _logger.error("Erro ao enviar mensagem: %s", str(e))
            raise UserError(_("❌ Erro ao enviar mensagem: %s") % str(e))
    
    def _get_instance_name(self):
        """Obtiene el nombre de la instancia desde la API"""
        try:
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            # Buscar la instancia por ID para obtener el nombre
            url = f"{self.company_id.evolution_api_url.rstrip('/')}/instance/fetchInstances"
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code == 200:
                instances_data = response.json()
                
                # Buscar instâncias em diferentes formatos
                available_instances = []
                if isinstance(instances_data, dict):
                    for key in ['response', 'instances', 'data', 'result']:
                        if key in instances_data:
                            available_instances = instances_data[key]
                            break
                elif isinstance(instances_data, list):
                    available_instances = instances_data
                
                if available_instances:
                    target_id = self.evolution_instance_id
                    for inst in available_instances:
                        if isinstance(inst, dict):
                            instance_id = inst.get('id') or inst.get('_id')
                            if instance_id == target_id:
                                return inst.get('name', 'default')
            
            return None
            
        except Exception as e:
            _logger.error("Erro ao obter nome da instância: %s", str(e))
            return None
    
    def action_test_send_message(self):
        """Método de prueba para enviar un mensaje de test"""
        self.ensure_one()
        
        try:
            # Enviar mensaje de prueba al número configurado
            test_message = "🧪 Teste de mensagem via Evolution API - " + fields.Datetime.now().strftime("%d/%m/%Y %H:%M:%S")
            
            # Usar el número de la instancia como destino de prueba
            if hasattr(self, 'evolution_phone') and self.evolution_phone:
                test_phone = self.evolution_phone
            else:
                # Número por defecto para pruebas
                test_phone = "5492616814944"  # Número de la instancia según el debug
            
            result = self.action_send_message_via_webhook(test_phone, test_message)
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Teste de Mensagem'),
                    'message': _('✅ Mensagem de teste enviada com sucesso!\n\nResultado: %s') % str(result),
                    'type': 'success',
                }
            }
            
        except Exception as e:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Erro no Teste'),
                    'message': _('❌ Erro ao enviar mensagem de teste: %s') % str(e),
                    'type': 'danger',
                }
            }

    def action_test_chatwoot_webhook(self):
        """Método de prueba específico para el endpoint correcto de chatwoot webhook"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        try:
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            base_url = self.company_id.evolution_api_url.rstrip('/')
            instance_name = self._get_instance_name()
            
            if not instance_name:
                raise UserError(_("❌ Não foi possível obter o nome da instância"))
            
            # Endpoint correcto identificado
            endpoint = f"{base_url}/chatwoot/webhook/{instance_name}"
            
            # Diferentes payloads para probar
            test_payloads = [
                {
                    "name": "Payload Simples",
                    "data": {
                        "event": "message",
                        "type": "text",
                        "data": {
                            "number": "5492616814944",
                            "message": "🧪 Teste de mensagem via Chatwoot Webhook",
                            "timestamp": fields.Datetime.now().isoformat(),
                            "instance": instance_name
                        }
                    }
                },
                {
                    "name": "Payload Chatwoot Padrão",
                    "data": {
                        "event": "message",
                        "message_type": "text",
                        "content": "🧪 Teste de mensagem via Chatwoot Webhook",
                        "conversation": {
                            "id": "test",
                            "contact_inbox": {
                                "contact": {
                                    "phone_number": "5492616814944"
                                }
                            }
                        }
                    }
                },
                {
                    "name": "Payload Evolution API",
                    "data": {
                        "type": "message",
                        "number": "5492616814944",
                        "text": "🧪 Teste de mensagem via Evolution API",
                        "instance": instance_name
                    }
                }
            ]
            
            debug_info = "=== TESTE DO ENDPOINT CORRETO ===\n\n"
            debug_info += f"Endpoint: {endpoint}\n"
            debug_info += f"Nome da Instância: {instance_name}\n"
            debug_info += f"Token: {self.company_id.evolution_global_token[:10]}...\n\n"
            
            for i, test in enumerate(test_payloads, 1):
                debug_info += f"Teste {i}: {test['name']}\n"
                debug_info += f"Payload: {test['data']}\n"
                
                try:
                    response = requests.post(endpoint, headers=headers, json=test['data'], timeout=10)
                    debug_info += f"  Status: {response.status_code}\n"
                    
                    if response.status_code == 200:
                        debug_info += f"  ✅ SUCESSO! Mensagem enviada!\n"
                        debug_info += f"  Resposta: {response.text}\n"
                    elif response.status_code == 400:
                        debug_info += f"  ⚠️  Bad Request - Payload inválido\n"
                        debug_info += f"  Resposta: {response.text}\n"
                    elif response.status_code == 401:
                        debug_info += f"  ❌ Não autorizado\n"
                    elif response.status_code == 404:
                        debug_info += f"  ❌ Endpoint não encontrado\n"
                    else:
                        debug_info += f"  ❓ Status inesperado: {response.status_code}\n"
                        debug_info += f"  Resposta: {response.text}\n"
                        
                except Exception as e:
                    debug_info += f"  ❌ Erro: {str(e)}\n"
                
                debug_info += "  " + "-"*50 + "\n\n"
            
            # Crear registro temporal con la información de debug
            response_record = self.env['api.response'].create({
                'response': debug_info
            })
            
            return {
                'name': _('Teste do Endpoint Correto'),
                'type': 'ir.actions.act_window',
                'res_model': 'api.response',
                'view_mode': 'form',
                'view_id': False,
                'res_id': response_record.id,
                'target': 'new',
            }
                
        except Exception as e:
            _logger.error("Erro ao testar chatwoot webhook: %s", str(e))
            raise UserError(_("❌ Erro ao testar chatwoot webhook: %s") % str(e))

    def action_send_message_via_evolution_api(self, phone_number, message_text, media_url=None):
        """Método para enviar mensajes usando el endpoint correcto de Evolution API"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        if not self.evolution_instance_id:
            raise UserError(_("❌ A instância não foi sincronizada. Use 'Sincronizar Instância' primeiro."))
        
        try:
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            base_url = self.company_id.evolution_api_url.rstrip('/')
            instance_name = self._get_instance_name()
            
            if not instance_name:
                raise UserError(_("❌ Não foi possível obter o nome da instância"))
            
            # Usar el endpoint correcto de Evolution API (basado en n8n)
            endpoint = f"{base_url}/instance/{instance_name}/message/sendText"
            
            # Payload correcto para Evolution API
            payload = {
                "number": phone_number,
                "text": message_text,
                "instanceName": instance_name
            }
            
            if media_url:
                # Si hay media, cambiar endpoint y payload
                endpoint = f"{base_url}/instance/{instance_name}/message/sendMedia"
                payload = {
                    "number": phone_number,
                    "mediaMessage": {
                        "mediatype": "image",  # o "document", "audio", "video"
                        "media": media_url
                    },
                    "instanceName": instance_name
                }
            
            _logger.info("Enviando mensaje via Evolution API: %s", endpoint)
            _logger.info("Payload: %s", payload)
            
            response = requests.post(endpoint, headers=headers, json=payload, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                _logger.info("Mensagem enviada com sucesso: %s", result)
                return result
            else:
                error_msg = f"Erro HTTP {response.status_code}: {response.text}"
                _logger.error(error_msg)
                raise UserError(f"❌ {error_msg}")
                
        except Exception as e:
            _logger.error("Erro ao enviar mensagem: %s", str(e))
            raise UserError(_("❌ Erro ao enviar mensagem: %s") % str(e))
    
    def action_test_evolution_endpoints(self):
        """Método de prueba para los endpoints correctos de Evolution API"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        try:
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            base_url = self.company_id.evolution_api_url.rstrip('/')
            instance_name = self._get_instance_name()
            
            if not instance_name:
                raise UserError(_("❌ Não foi possível obter o nome da instância"))
            
            # Endpoints correctos basados en n8n
            test_endpoints = [
                f"{base_url}/instance/{instance_name}/message/sendText",
                f"{base_url}/instance/{instance_name}/message/sendMedia",
                f"{base_url}/instance/{instance_name}/typebot",
                f"{base_url}/instance/{instance_name}/integration",
                f"{base_url}/instance/{instance_name}/chat/send",
                f"{base_url}/instance/{instance_name}/chat/sendText",
            ]
            
            debug_info = "=== TESTE DOS ENDPOINTS CORRETOS ===\n\n"
            debug_info += f"URL Base: {base_url}\n"
            debug_info += f"Nome da Instância: {instance_name}\n"
            debug_info += f"Token: {self.company_id.evolution_global_token[:10]}...\n\n"
            
            for i, endpoint in enumerate(test_endpoints, 1):
                debug_info += f"Teste {i}: {endpoint}\n"
                
                try:
                    # Probar con payload simple
                    test_payload = {
                        "number": "5492616814944",
                        "text": "🧪 Teste de mensagem",
                        "instanceName": instance_name
                    }
                    
                    response = requests.post(endpoint, headers=headers, json=test_payload, timeout=10)
                    debug_info += f"  Status: {response.status_code}\n"
                    
                    if response.status_code == 200:
                        debug_info += f"  ✅ ENDPOINT FUNCIONA!\n"
                        debug_info += f"  Resposta: {response.text}\n"
                    elif response.status_code == 400:
                        debug_info += f"  ⚠️  Bad Request - Endpoint existe mas payload inválido\n"
                        debug_info += f"  Resposta: {response.text}\n"
                    elif response.status_code == 401:
                        debug_info += f"  ❌ Não autorizado\n"
                    elif response.status_code == 404:
                        debug_info += f"  ❌ Endpoint não encontrado\n"
                    else:
                        debug_info += f"  ❓ Status inesperado: {response.status_code}\n"
                        debug_info += f"  Resposta: {response.text}\n"
                        
                except Exception as e:
                    debug_info += f"  ❌ Erro: {str(e)}\n"
                
                debug_info += "  " + "-"*50 + "\n\n"
            
            # Crear registro temporal con la información de debug
            response_record = self.env['api.response'].create({
                'response': debug_info
            })
            
            return {
                'name': _('Teste dos Endpoints Corretos'),
                'type': 'ir.actions.act_window',
                'res_model': 'api.response',
                'view_mode': 'form',
                'view_id': False,
                'res_id': response_record.id,
                'target': 'new',
            }
                
        except Exception as e:
            _logger.error("Erro ao testar evolution endpoints: %s", str(e))
            raise UserError(_("❌ Erro ao testar evolution endpoints: %s") % str(e))

    def action_explore_native_endpoints(self):
        """Método para explorar endpoints nativos de Evolution API para enviar mensajes"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        try:
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            base_url = self.company_id.evolution_api_url.rstrip('/')
            instance_name = self._get_instance_name()
            instance_id = self.evolution_instance_id
            
            # Endpoints nativos específicos de Evolution API
            native_endpoints = [
                # Endpoints de instancia nativos
                f"{base_url}/instance/{instance_id}/send",
                f"{base_url}/instance/{instance_id}/message",
                f"{base_url}/instance/{instance_id}/chat",
                f"{base_url}/instance/{instance_id}/sendText",
                f"{base_url}/instance/{instance_id}/sendMedia",
                
                # Endpoints con nombre de instancia
                f"{base_url}/instance/{instance_name}/send",
                f"{base_url}/instance/{instance_name}/message",
                f"{base_url}/instance/{instance_name}/chat",
                f"{base_url}/instance/{instance_name}/sendText",
                f"{base_url}/instance/{instance_name}/sendMedia",
                
                # Endpoints de mensaje nativos
                f"{base_url}/message/send/{instance_id}",
                f"{base_url}/message/send/{instance_name}",
                f"{base_url}/message/sendText/{instance_id}",
                f"{base_url}/message/sendText/{instance_name}",
                f"{base_url}/message/sendMedia/{instance_id}",
                f"{base_url}/message/sendMedia/{instance_name}",
                
                # Endpoints de chat nativos
                f"{base_url}/chat/send/{instance_id}",
                f"{base_url}/chat/send/{instance_name}",
                f"{base_url}/chat/sendText/{instance_id}",
                f"{base_url}/chat/sendText/{instance_name}",
                f"{base_url}/chat/sendMedia/{instance_id}",
                f"{base_url}/chat/sendMedia/{instance_name}",
                
                # Endpoints de API nativos
                f"{base_url}/api/instance/{instance_id}/send",
                f"{base_url}/api/instance/{instance_name}/send",
                f"{base_url}/api/message/send/{instance_id}",
                f"{base_url}/api/message/send/{instance_name}",
                
                # Endpoints de v1 nativos
                f"{base_url}/v1/instance/{instance_id}/send",
                f"{base_url}/v1/instance/{instance_name}/send",
                f"{base_url}/v1/message/send/{instance_id}",
                f"{base_url}/v1/message/send/{instance_name}",
                
                # Endpoints específicos de Evolution
                f"{base_url}/evolution/instance/{instance_id}/send",
                f"{base_url}/evolution/instance/{instance_name}/send",
                f"{base_url}/evolution/message/send/{instance_id}",
                f"{base_url}/evolution/message/send/{instance_name}",
            ]
            
            debug_info = "=== EXPLORAÇÃO DE ENDPOINTS NATIVOS ===\n\n"
            debug_info += f"URL Base: {base_url}\n"
            debug_info += f"Nome da Instância: {instance_name}\n"
            debug_info += f"ID da Instância: {instance_id}\n"
            debug_info += f"Token: {self.company_id.evolution_global_token[:10]}...\n\n"
            
            working_endpoints = []
            
            for i, endpoint in enumerate(native_endpoints, 1):
                debug_info += f"Teste {i:2d}: {endpoint}\n"
                
                try:
                    # Probar con POST (método correcto para enviar mensajes)
                    test_payload = {
                        "number": "5492616814944",
                        "text": "🧪 Teste de mensagem nativa"
                    }
                    
                    response = requests.post(endpoint, headers=headers, json=test_payload, timeout=10)
                    status = response.status_code
                    
                    debug_info += f"  Status: {status} (POST)\n"
                    
                    if status == 200:
                        debug_info += f"  ✅ ENDPOINT NATIVO FUNCIONA!\n"
                        debug_info += f"  Resposta: {response.text}\n"
                        working_endpoints.append((endpoint, "POST", status, response.text))
                    elif status == 201:
                        debug_info += f"  ✅ ENDPOINT NATIVO FUNCIONA! (Created)\n"
                        debug_info += f"  Resposta: {response.text}\n"
                        working_endpoints.append((endpoint, "POST", status, response.text))
                    elif status == 400:
                        debug_info += f"  ⚠️  Bad Request - Endpoint existe mas payload inválido\n"
                        debug_info += f"  Resposta: {response.text}\n"
                        working_endpoints.append((endpoint, "POST", status, response.text))
                    elif status == 401:
                        debug_info += f"  ❌ Não autorizado\n"
                    elif status == 404:
                        debug_info += f"  ❌ Endpoint não encontrado\n"
                    elif status == 405:
                        debug_info += f"  ⚠️  Método não permitido\n"
                    else:
                        debug_info += f"  ❓ Status inesperado: {status}\n"
                        debug_info += f"  Resposta: {response.text}\n"
                        
                except Exception as e:
                    debug_info += f"  ❌ Erro: {str(e)}\n"
                
                debug_info += "  " + "-"*50 + "\n\n"
            
            # Resumen de endpoints que funcionan
            if working_endpoints:
                debug_info += "=== ENDPOINTS NATIVOS QUE FUNCIONAM ===\n\n"
                for endpoint, method, status, response in working_endpoints:
                    debug_info += f"✅ {endpoint} ({method}) - Status: {status}\n"
                    debug_info += f"   Resposta: {response}\n\n"
            else:
                debug_info += "❌ Nenhum endpoint nativo funcionou!\n"
            
            # Crear registro temporal con la información de debug
            response_record = self.env['api.response'].create({
                'response': debug_info
            })
            
            return {
                'name': _('Exploração de Endpoints Nativos'),
                'type': 'ir.actions.act_window',
                'res_model': 'api.response',
                'view_mode': 'form',
                'view_id': False,
                'res_id': response_record.id,
                'target': 'new',
            }
                
        except Exception as e:
            _logger.error("Erro ao explorar endpoints nativos: %s", str(e))
            raise UserError(_("❌ Erro ao explorar endpoints nativos: %s") % str(e))

    def action_test_native_endpoint(self):
        """Método de prueba específico para el endpoint nativo que funciona"""
        self.ensure_one()
        
        if not self.company_id.evolution_api_url or not self.company_id.evolution_global_token:
            raise UserError(_("❌ Configuração de Evolution API incompleta na empresa"))
        
        try:
            headers = {
                'apikey': self.company_id.evolution_global_token,
                'Content-Type': 'application/json'
            }
            
            base_url = self.company_id.evolution_api_url.rstrip('/')
            instance_name = self._get_instance_name()
            
            if not instance_name:
                raise UserError(_("❌ Não foi possível obter o nome da instância"))
            
            # Endpoint nativo que SÍ funciona
            endpoint = f"{base_url}/message/sendText/{instance_name}"
            
            # Mensaje de prueba
            test_message = "🎉 TESTE FINAL: Mensagem enviada via endpoint nativo de Evolution API! - " + fields.Datetime.now().strftime("%d/%m/%Y %H:%M:%S")
            
            payload = {
                "number": "5492616814944",  # Número de la instancia para pruebas
                "text": test_message
            }
            
            _logger.info("Testando endpoint nativo: %s", endpoint)
            _logger.info("Payload: %s", payload)
            
            response = requests.post(endpoint, headers=headers, json=payload, timeout=30)
            
            if response.status_code == 200 or response.status_code == 201:
                result = response.json()
                _logger.info("✅ TESTE BEM-SUCEDIDO! Mensagem enviada: %s", result)
                
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('🎉 TESTE BEM-SUCEDIDO!'),
                        'message': _('✅ Mensagem enviada via endpoint nativo!\n\nEndpoint: %s\nStatus: %s\nResposta: %s') % (
                            endpoint,
                            response.status_code,
                            str(result)
                        ),
                        'type': 'success',
                    }
                }
            else:
                error_msg = f"Erro HTTP {response.status_code}: {response.text}"
                _logger.error("❌ TESTE FALHOU: %s", error_msg)
                
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('❌ TESTE FALHOU'),
                        'message': _('Erro ao enviar mensagem: %s') % error_msg,
                        'type': 'danger',
                    }
                }
                
        except Exception as e:
            _logger.error("Erro no teste do endpoint nativo: %s", str(e))
            raise UserError(_("❌ Erro no teste: %s") % str(e))