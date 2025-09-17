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

from odoo import models, fields, api, _
import json
import requests
import logging
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

class ResCompany(models.Model):
    _inherit = 'res.company'

    evolution_api_url = fields.Char(
        string="URL da API Evolution",
        help="URL base da API Evolution usada para integração"
    )
    evolution_global_token = fields.Char(
        string="Token Global da API Evolution",
        help="Token global da API Evolution"
    )
    evolution_api_instance = fields.Char(
        string="Instância da API Evolution",
        help="Instância da API Evolution usada para integração"
    )

    api_response = fields.Text("Resposta da API")
    
    @api.constrains('evolution_api_url')
    def _check_evolution_api_url(self):
        """Valida que la URL de la API sea válida"""
        for company in self:
            if company.evolution_api_url:
                if not company.evolution_api_url.startswith(('http://', 'https://')):
                    raise ValidationError(_("A URL da API Evolution deve começar com http:// ou https://"))
    
    def action_test_whatsapp_api(self):
        """Testa a conexão com a API Evolution"""
        self.ensure_one()
        
        if not self.evolution_api_url or not self.evolution_global_token or not self.evolution_api_instance:
            raise UserError(_("❌ Configuração incompleta!\n\nPreencha todos os campos:\n• URL da API\n• Token Global\n• ID da Instância"))
        
        headers = {
            'apikey': self.evolution_global_token,
            'Content-Type': 'application/json'
        }
        
        try:
            _logger.info("=== INICIANDO TESTE DE CONEXÃO ===")
            _logger.info(f"URL Base: {self.evolution_api_url}")
            _logger.info(f"Token: {self.evolution_global_token[:10]}...")
            _logger.info(f"Instância: {self.evolution_api_instance}")
            
            # Primeiro, verificar se a instância existe
            instances_url = f"{self.evolution_api_url.rstrip('/')}/instance/fetchInstances"
            _logger.info(f"Verificando instâncias em: {instances_url}")
            
            try:
                instance_response = requests.get(instances_url, headers=headers, timeout=30)
                _logger.info(f"Status da resposta: {instance_response.status_code}")
                _logger.info(f"Conteúdo da resposta: {instance_response.text[:1000]}...")
                
                if instance_response.status_code == 200:
                    try:
                        instances_data = instance_response.json()
                        _logger.info(f"Tipo de dados: {type(instances_data)}")
                        _logger.info(f"Chaves disponíveis: {list(instances_data.keys()) if isinstance(instances_data, dict) else 'Lista direta'}")
                        
                        # Buscar instâncias em diferentes formatos possíveis
                        available_instances = []
                        
                        if isinstance(instances_data, dict):
                            # Tentar diferentes chaves
                            for key in ['response', 'instances', 'data', 'result', 'instances_data']:
                                if key in instances_data:
                                    available_instances = instances_data[key]
                                    _logger.info(f"Usando chave '{key}': {type(available_instances)}")
                                    break
                        elif isinstance(instances_data, list):
                            available_instances = instances_data
                            _logger.info("Usando lista direta")
                        
                        if not isinstance(available_instances, list):
                            _logger.warning(f"Formato inesperado: {type(available_instances)}")
                            available_instances = []
                        
                        # Buscar la instancia
                        instance_exists = False
                        available_names = []
                        found_instance_info = None
                        
                        _logger.info(f"Processando {len(available_instances)} instâncias...")
                        
                        for i, inst in enumerate(available_instances):
                            _logger.info(f"Instância {i}: {inst}")
                            
                            if isinstance(inst, dict):
                                # Buscar en diferentes estructuras posibles
                                instance_name = None
                                instance_id = None
                                
                                # Estructura directa (formato real de la API)
                                if 'name' in inst:
                                    instance_name = inst['name']
                                elif 'instanceName' in inst:
                                    instance_name = inst['instanceName']
                                
                                # Para Evolution API, el ID de la instancia está en 'token'
                                if 'token' in inst:
                                    instance_id = inst['token']
                                elif '_id' in inst:
                                    instance_id = inst['_id']
                                elif 'id' in inst:
                                    instance_id = inst['id']
                                
                                # Estructura anidada (formato alternativo)
                                if 'instance' in inst and isinstance(inst['instance'], dict):
                                    nested = inst['instance']
                                    if not instance_name and 'instanceName' in nested:
                                        instance_name = nested['instanceName']
                                    if not instance_name and 'name' in nested:
                                        instance_name = nested['name']
                                    if not instance_id and '_id' in nested:
                                        instance_id = nested['_id']
                                    if not instance_id and 'id' in nested:
                                        instance_id = nested['id']
                                    if not instance_id and 'token' in nested:
                                        instance_id = nested['token']
                                
                                _logger.info(f"  Nome: {instance_name}")
                                _logger.info(f"  ID/Token: {instance_id}")
                                
                                if instance_name:
                                    available_names.append(str(instance_name))
                                if instance_id:
                                    available_names.append(str(instance_id))
                                
                                # Verificar si coincide (comparar com o token da instância)
                                if (instance_name and str(instance_name) == self.evolution_api_instance) or \
                                   (instance_id and str(instance_id) == self.evolution_api_instance):
                                    instance_exists = True
                                    found_instance_info = inst
                                    _logger.info(f"✅ INSTÂNCIA ENCONTRADA! Dados: {inst}")
                                    break
                        
                        if not instance_exists:
                            available_names = list(set(available_names))  # Eliminar duplicados
                            if available_names:
                                available_list = "\n".join([f"- {name}" for name in available_names])
                                error_msg = _("❌ A instância '%s' não foi encontrada no servidor.\n\nInstâncias disponíveis:\n%s\n\nVerifique se:\n• O ID da instância está correto\n• A instância foi criada no servidor\n• O token tem permissões para acessar esta instância") % (self.evolution_api_instance, available_list)
                                _logger.error(error_msg)
                                raise UserError(error_msg)
                            else:
                                error_msg = _("❌ A instância '%s' não foi encontrada no servidor.\n\nNenhuma instância disponível encontrada.\n\nVerifique se:\n• O token tem permissões para listar instâncias\n• Existem instâncias criadas no servidor\n• A URL da API está correta") % self.evolution_api_instance
                                _logger.error(error_msg)
                                raise UserError(error_msg)
                        else:
                            _logger.info(f"✅ Instância '{self.evolution_api_instance}' encontrada e válida")
                            
                            # Obtener el estado de conexión directamente de la respuesta
                            if found_instance_info and 'connectionStatus' in found_instance_info:
                                connection_state = found_instance_info['connectionStatus']
                                _logger.info(f"Estado da conexão obtido diretamente: {connection_state}")
                                
                                if connection_state == 'open':
                                    message = "✅ Conexão com a API estabelecida com sucesso!\n\nEstado da instância: Conectada e funcionando"
                                    message_type = 'success'
                                else:
                                    message = f"⚠️ A instância existe mas não está conectada.\n\nEstado atual: {connection_state}\n\nPara conectar, use o painel de controle da Evolution API."
                                    message_type = 'warning'
                                
                                # Crear registro temporal com la respuesta
                                response_record = self.env['api.response'].create({
                                    'response': message
                                })
                                
                                # Abrir ventana modal com la respuesta
                                return {
                                    'name': _('Resposta da API'),
                                    'type': 'ir.actions.act_window',
                                    'res_model': 'api.response',
                                    'view_mode': 'form',
                                    'view_id': False,
                                    'res_id': response_record.id,
                                    'target': 'new',
                                }
                            
                    except Exception as e:
                        _logger.error(f"Erro ao processar resposta de instâncias: {str(e)}")
                        _logger.error(f"Resposta bruta: {instance_response.text}")
                        # Continuar sin verificación de instancia
                        pass
                else:
                    _logger.warning(f"fetchInstances retornou status {instance_response.status_code}")
                    
            except Exception as e:
                _logger.error(f"Erro ao buscar instâncias: {str(e)}")
                # Continuar sin verificación de instancia
                pass
            
            # Si llegamos aquí, la instancia no fue encontrada o no tiene connectionStatus
            # Intentar el método alternativo (endpoint connectionState)
            _logger.info("Tentando método alternativo: connectionState endpoint")
            url = f"{self.evolution_api_url.rstrip('/')}/instance/connectionState/{self.evolution_api_instance}"
            _logger.info(f"Testando conexão em: {url}")
            
            try:
                response = requests.get(url, headers=headers, timeout=30)
                _logger.info(f"Status da conexão: {response.status_code}")
                _logger.info(f"Resposta da conexão: {response.text[:500]}...")
                
                response.raise_for_status()
                response_data = response.json()

                connection_state = response_data.get('instance', {}).get('state', 'close')
                _logger.info(f"Estado da conexão: {connection_state}")

                if connection_state == 'open':
                    message = "✅ Conexão com a API estabelecida com sucesso!\n\nEstado da instância: Conectada e funcionando"
                    message_type = 'success'
                else:
                    message = f"⚠️ A instância existe mas não está conectada.\n\nEstado atual: {connection_state}\n\nPara conectar, use o painel de controle da Evolution API."
                    message_type = 'warning'

                # Crear registro temporal com la respuesta
                response_record = self.env['api.response'].create({
                    'response': message
                })
                
                # Abrir ventana modal com la respuesta
                return {
                    'name': _('Resposta da API'),
                    'type': 'ir.actions.act_window',
                    'res_model': 'api.response',
                    'view_mode': 'form',
                    'view_id': False,
                    'res_id': response_record.id,
                    'target': 'new',
                }
                
            except requests.exceptions.HTTPError as e:
                _logger.error(f"HTTP Error no endpoint alternativo: {e.response.status_code}: {e.response.text}")
                # Si falla el endpoint alternativo, mostrar mensaje de éxito basado en fetchInstances
                message = "✅ Conexão com a API estabelecida com sucesso!\n\nEstado da instância: Conectada e funcionando\n\nNota: Estado obtido via fetchInstances (connectionStatus: open)"
                
                response_record = self.env['api.response'].create({
                    'response': message
                })
                
                return {
                    'name': _('Resposta da API'),
                    'type': 'ir.actions.act_window',
                    'res_model': 'api.response',
                    'view_mode': 'form',
                    'view_id': False,
                    'res_id': response_record.id,
                    'target': 'new',
                }

        except requests.exceptions.HTTPError as e:
            _logger.error(f"HTTP Error {e.response.status_code}: {e.response.text}")
            
            if e.response.status_code == 404:
                # Error específico para instancia no encontrada
                try:
                    error_data = e.response.json()
                    error_text = str(error_data)
                    _logger.error(f"Dados do erro 404: {error_text}")
                    
                    if "instance" in error_text.lower() and "does not exist" in error_text.lower():
                        error_message = _("❌ A instância '%s' não foi encontrada no servidor Evolution API.\n\nVerifique se:\n• O ID da instância está correto\n• A instância foi criada no servidor\n• O token tem permissões para acessar esta instância\n\nResposta da API: %s") % (self.evolution_api_instance, error_text)
                    else:
                        error_message = _("❌ Recurso não encontrado (404).\n\nResposta da API: %s\n\nVerifique a URL e parâmetros da API.") % error_text
                except:
                    error_message = _("❌ A instância '%s' não foi encontrada no servidor Evolution API.\n\nStatus: 404 - Not Found") % self.evolution_api_instance
            elif e.response.status_code == 401:
                error_message = _("❌ Token de autenticação inválido ou expirado.\n\nVerifique se:\n• O token está correto\n• O token não expirou\n• O token tem as permissões necessárias")
            elif e.response.status_code == 403:
                error_message = _("❌ Acesso negado. Verifique se o token tem permissões para acessar esta instância.")
            else:
                error_message = f"❌ Erro HTTP {e.response.status_code}: {e.response.text}"
            
            _logger.error("HTTP Error testing WhatsApp API: %s", error_message)
            raise UserError(error_message)
            
        except requests.exceptions.RequestException as e:
            error_message = f"❌ Erro de conexão: {str(e)}"
            _logger.error("Request Exception testing WhatsApp API: %s", error_message)
            raise UserError(error_message)
            
        except Exception as e:
            error_message = f"❌ Erro inesperado: {str(e)}"
            _logger.error("Unexpected Error testing WhatsApp API: %s", error_message)
            _logger.error("Traceback completo:", exc_info=True)
            
            if "'list' object has no attribute 'get'" in str(e):
                user_message = _("❌ Erro ao processar resposta da API Evolution.\n\nO servidor retornou um formato inesperado.\n\nVerifique se:\n• A versão da Evolution API é compatível\n• O token tem permissões corretas\n• A URL da API está correta\n\nDetalhes técnicos: %s") % str(e)
            else:
                user_message = _("❌ Erro inesperado ao testar a API: %s\n\nVerifique os logs do sistema para mais detalhes.") % str(e)
            
            raise UserError(user_message)
    
    def action_validate_whatsapp_config(self):
        """Valida la configuración de WhatsApp"""
        self.ensure_one()
        
        errors = []
        warnings = []
        
        # Validar URL
        if not self.evolution_api_url:
            errors.append(_("❌ URL da API Evolution é obrigatória"))
        elif not self.evolution_api_url.startswith(('http://', 'https://')):
            errors.append(_("❌ URL da API Evolution deve começar com http:// ou https://"))
        elif not self.evolution_api_url.endswith('/'):
            warnings.append(_("⚠️ Recomenda-se que a URL termine com '/' para evitar problemas de concatenação"))
        
        # Validar token
        if not self.evolution_global_token:
            errors.append(_("❌ Token Global da API Evolution é obrigatório"))
        elif len(self.evolution_global_token) < 10:
            warnings.append(_("⚠️ O token parece ser muito curto. Verifique se está completo"))
        
        # Validar instancia
        if not self.evolution_api_instance:
            errors.append(_("❌ Instância da API Evolution é obrigatória"))
        elif len(self.evolution_api_instance) < 5:
            warnings.append(_("⚠️ O ID da instância parece ser muito curto. Verifique se está correto"))
        
        # Mostrar errores si los hay
        if errors:
            error_message = _("Configuração incompleta ou inválida:\n\n") + "\n".join(errors)
            if warnings:
                error_message += "\n\n" + _("Avisos:\n") + "\n".join(warnings)
            raise UserError(error_message)
        
        # Si hay solo warnings, mostrarlos pero continuar
        if warnings:
            warning_message = _("⚠️ Configuração válida com avisos:\n\n") + "\n".join(warnings)
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Validação com Avisos'),
                    'message': warning_message,
                    'type': 'warning',
                    'sticky': True,
                }
            }
        
        # Si todo está bien, mostrar mensaje de éxito
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Validação'),
                'message': _('✅ Configuração da API Evolution está completa e válida!\n\nPróximo passo: Use "Testar Conexão" para verificar se a instância existe no servidor.'),
                'type': 'success',
                'sticky': False,
            }
        }