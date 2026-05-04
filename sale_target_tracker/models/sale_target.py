from odoo import models, fields, api
from datetime import date
import calendar
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta

class SaleTarget(models.Model):
    _name = 'sale.target'
    _description = 'Sales Target'
    _rec_name = 'name'
    _inherit = ['mail.thread','mail.activity.mixin']

    name = fields.Char(string="Reference", compute="_compute_name", store=True)
    period_type = fields.Selection([
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
        ('yearly', 'Yearly')
    ], string="Period Type", default='monthly', required=True)

    company_id = fields.Many2one('res.company', string='Company', required=True,
                                 default=lambda self: self.env.company)

    date_from = fields.Date(string="From Date", required=True)
    date_to = fields.Date(string="To Date", required=True)

    line_ids = fields.One2many('sale.target.line', 'target_id', string="Target Lines")
    total_target = fields.Float(string="Total Target", compute="_compute_totals", store=True)
    total_achieved = fields.Float(string="Total Achievement", compute="_compute_totals", store=True)
    total_achievement_percent = fields.Float(string="Total Achievement (%)", compute="_compute_total_percent", store=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('cancel', 'Cancelled'),
    ], string='Status', default='draft', tracking=True)


    def action_confirm(self):
        for rec in self:
            rec.state = 'confirmed'

    def action_cancel(self):
        for rec in self:
            rec.state = 'cancel'

    def action_reset_to_draft(self):
        for rec in self:
            rec.state = 'draft'

    @api.depends('period_type', 'date_from', 'date_to')
    def _compute_name(self):
        for rec in self:
            period = dict(self._fields['period_type'].selection).get(rec.period_type, '')
            rec.name = f"Sales Target - {period} ({rec.date_from} to {rec.date_to})"

    @api.onchange('period_type')
    def _onchange_period_type(self):
        today = fields.Date.today()
        year = today.year
        month = today.month
        if self.period_type == 'monthly':
            self.date_from = today.replace(day=1)
            last_day = calendar.monthrange(year, month)[1]
            self.date_to = today.replace(day=last_day)
        elif self.period_type == 'quarterly':
            if 1 <= month <= 3:
                self.date_from = date(year, 1, 1); self.date_to = date(year, 3, 31)
            elif 4 <= month <= 6:
                self.date_from = date(year, 4, 1); self.date_to = date(year, 6, 30)
            elif 7 <= month <= 9:
                self.date_from = date(year, 7, 1); self.date_to = date(year, 9, 30)
            else:
                self.date_from = date(year, 10, 1); self.date_to = date(year, 12, 31)
        elif self.period_type == 'yearly':
            self.date_from = date(year, 1, 1); self.date_to = date(year, 12, 31)

    @api.depends('line_ids.target_amount', 'line_ids.achieved_amount')
    def _compute_totals(self):
        for rec in self:
            rec.total_target = sum(rec.line_ids.mapped('target_amount'))
            rec.total_achieved = sum(rec.line_ids.mapped('achieved_amount'))

    @api.depends('total_target', 'total_achieved')
    def _compute_total_percent(self):
        for rec in self:
            if rec.total_target > 0:
                percent = (rec.total_achieved / rec.total_target) * 100
                rec.total_achievement_percent = min(percent, 100)
            else:
                rec.total_achievement_percent = 0.0


    @api.constrains('period_type', 'date_from', 'date_to')
    def _check_dates_and_period(self):
        for rec in self:
            if rec.date_from and rec.date_to:
                if rec.date_to <= rec.date_from:
                    raise ValidationError("The 'To Date' must be later than the 'From Date'!")

                diff = relativedelta(rec.date_to, rec.date_from)
                total_months = diff.years * 12 + diff.months

                if rec.period_type == 'monthly':
                    if total_months > 1 or (total_months == 1 and diff.days > 0):
                        raise ValidationError("For 'Monthly' period, the date range cannot exceed 1 month!")
                elif rec.period_type == 'quarterly':
                    if total_months > 3 or (total_months == 3 and diff.days > 0):
                        raise ValidationError("For 'Quarterly' period, the date range cannot exceed 3 months!")
                elif rec.period_type == 'yearly':
                    if total_months > 12 or (total_months == 12 and diff.days > 0):
                        raise ValidationError("For 'Yearly' period, the date range cannot exceed 12 months!")


    @api.constrains('line_ids')
    def _check_duplicate_salesperson(self):
        for rec in self:
            user_ids = []
            for line in rec.line_ids:
                if line.user_id.id in user_ids:
                    raise ValidationError(f"Salesperson '{line.user_id.name}' is already added!")
                user_ids.append(line.user_id.id)

class SaleTargetLine(models.Model):
    _name = 'sale.target.line'
    _description = 'Sales Target Line'

    target_id = fields.Many2one('sale.target', ondelete='cascade')
    user_id = fields.Many2one('res.users', string="Sales Person", required=True)
    team_id = fields.Many2one('crm.team', string="Team")
    target_amount = fields.Float(string="Target Amount")
    achieved_amount = fields.Float(string="Achieved Amount", compute="_compute_metrics")
    achievement_percent = fields.Float(string="Achievement %", compute="_compute_metrics")
    commission_amount = fields.Float(string="Commission", compute="_compute_metrics")

    _sql_constraints = [
        ('unique_salesperson_per_target',
         'unique(target_id, user_id)',
         'This Salesperson is already assigned to this Target Period! You cannot add them twice.')
    ]

    @api.constrains('user_id', 'target_id')
    def _check_global_duplicate(self):
        for line in self:
            overlapping_target = self.search([
                ('id', '!=', line.id),
                ('user_id', '=', line.user_id.id),
                ('target_id.date_from', '<=', line.target_id.date_to),
                ('target_id.date_to', '>=', line.target_id.date_from),
            ], limit=1)

            if overlapping_target:
                raise ValidationError(
                    f"Salesperson '{line.user_id.name}' already has a target set for a period that overlaps with this date range ({overlapping_target.target_id.name})!")

    @api.depends('user_id', 'target_amount', 'target_id.date_from', 'target_id.date_to')
    def _compute_metrics(self):
        for line in self:
            if line.target_id and line.target_id.date_from and line.target_id.date_to and line.user_id:
                invoices = self.env['account.move'].search([
                    ('invoice_user_id', '=', line.user_id.id),
                    ('move_type', 'in', ['out_invoice', 'out_refund']),
                    ('state', '=', 'posted'),
                    ('invoice_date', '>=', line.target_id.date_from),
                    ('invoice_date', '<=', line.target_id.date_to),
                    ('company_id', '=', line.target_id.company_id.id)
                ])

                total_achieved = sum(inv.amount_untaxed if inv.move_type == 'out_invoice' else -inv.amount_untaxed for inv in invoices)
                line.achieved_amount = total_achieved
                line.achievement_percent = (line.achieved_amount / line.target_amount * 100) if line.target_amount > 0 else 0.0

                tier = self.env['sale.commission.tier'].search([
                    ('min_achievement', '<=', line.achievement_percent),
                    ('max_achievement', '>=', line.achievement_percent)
                ], limit=1)
                line.commission_amount = (line.achieved_amount * tier.commission_rate / 100) if tier else 0.0
            else:
                line.achieved_amount = 0.0
                line.achievement_percent = 0.0
                line.commission_amount = 0.0