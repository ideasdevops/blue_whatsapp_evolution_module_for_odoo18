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
#    MERCHANTABILITY or FITNESS FOR ANY PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
#############################################################################

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_send_whatsapp(self):
        """Abre el wizard para enviar mensaje WhatsApp del presupuesto"""
        self.ensure_one()
        
        if not self.partner_id.mobile and not self.partner_id.phone:
            raise UserError(_("❌ O cliente não possui número de telefone cadastrado.\n\nAdicione um número de telefone no cadastro do cliente para enviar mensagens WhatsApp."))
        
        # Buscar uma conta WhatsApp ativa para a empresa
        whatsapp_account = self.env['blue.whatsapp.account'].search([
            ('company_id', '=', self.company_id.id),
            ('active', '=', True)
        ], limit=1)
        
        if not whatsapp_account:
            raise UserError(_("❌ Nenhuma conta WhatsApp configurada para esta empresa.\n\nConfigure uma conta WhatsApp em 'Contas WhatsApp' primeiro."))
        
        # Preparar mensaje del presupuesto
        message = self._prepare_whatsapp_message()
        
        # Abrir wizard de envío
        return {
            'name': _('Enviar WhatsApp - Presupuesto'),
            'type': 'ir.actions.act_window',
            'res_model': 'whatsapp.send.message',
            'view_mode': 'form',
            'view_id': False,
            'target': 'new',
            'context': {
                'default_partner_id': self.partner_id.id,
                'default_mobile': self.partner_id.mobile or self.partner_id.phone,
                'default_message': message,
                'default_whatsapp_account_id': whatsapp_account.id,
                'default_reference': f'Presupuesto {self.name}',
            }
        }

    def _prepare_whatsapp_message(self):
        """Prepara el mensaje del presupuesto para WhatsApp"""
        message = f"*Presupuesto {self.name}*\n\n"
        message += f"*Cliente:* {self.partner_id.name}\n"
        message += f"*Fecha:* {self.date_order.strftime('%d/%m/%Y')}\n"
        message += f"*Total:* ${self.amount_total:.2f}\n\n"
        
        if self.order_line:
            message += "*Productos:*\n"
            for line in self.order_line[:5]:  # Solo primeros 5 productos
                message += f"• {line.product_id.name} - Qty: {line.product_uom_qty} - ${line.price_subtotal:.2f}\n"
            
            if len(self.order_line) > 5:
                message += f"... e mais {len(self.order_line) - 5} produtos\n"
        
        message += f"\n*Estado:* {dict(self._fields['state'].selection).get(self.state, self.state)}\n"
        
        if self.validity_date:
            message += f"*Válido até:* {self.validity_date.strftime('%d/%m/%Y')}\n"
        
        message += "\nPara mais informações, entre em contato conosco."
        
        return message
