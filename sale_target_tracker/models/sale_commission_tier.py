from odoo import models, fields

class SaleCommissionTier(models.Model):
    _name = 'sale.commission.tier'
    _description = 'Commission Tier'

    name = fields.Char(string="Tier Name", required=True)
    min_achievement = fields.Float(string="Min Achievement (%)")
    max_achievement = fields.Float(string="Max Achievement (%)")
    commission_rate = fields.Float(string="Commission Rate (%)")