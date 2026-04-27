from odoo import models, fields, api


class SaleTarget(models.Model):
    _name = 'sale.target'
    _description = 'Sales Target & Achievement'
    _inherit = ['mail.thread']

    user_id = fields.Many2one('res.users', string="Salesperson", required=True, tracking=True)
    team_id = fields.Many2one('crm.team', string="Sales Team")
    period_type = fields.Selection([
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
        ('yearly', 'Yearly')
    ], string="Period Type", default='monthly', required=True)

    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    target_amount = fields.Float(string="Target Amount", required=True)

    achieved_amount = fields.Float(string="Achieved Amount", compute="_compute_achievement", store=True)
    achievement_percent = fields.Float(string="Achievement (%)", compute="_compute_achievement", store=True)
    commission_amount = fields.Float(string="Commission Amount", compute="_compute_commission", store=True)
    state = fields.Selection([('active', 'Active'), ('closed', 'Closed')], default='active')

    @api.depends('user_id', 'date_from', 'date_to', 'target_amount')
    def _compute_achievement(self):
        for rec in self:
            orders = self.env['sale.order'].search([
                ('user_id', '=', rec.user_id.id),
                ('state', '=', 'sale'),
                ('date_order', '>=', rec.date_from),
                ('date_order', '<=', rec.date_to)
            ])
            rec.achieved_amount = sum(orders.mapped('amount_untaxed'))
            if rec.target_amount > 0:
                rec.achievement_percent = (rec.achieved_amount / rec.target_amount)
            else:
                rec.achievement_percent = 0

    @api.depends('achievement_percent', 'achieved_amount')
    def _compute_commission(self):
        for rec in self:

            current_achievement = rec.achievement_percent * 100

            tier = self.env['sale.commission.tier'].search([
                ('min_achievement', '<=', current_achievement),
                ('max_achievement', '>=', current_achievement)
            ], limit=1)

            if tier:
                rec.commission_amount = rec.achieved_amount * (tier.commission_rate / 100)
            else:
                rec.commission_amount = 0