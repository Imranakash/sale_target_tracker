{
    'name': 'Sales Target & Achievement Tracker',
    'version': '1.0',
    'category': 'Sales',
    'summary': 'Track sales targets and tiered commissions on Orders and Invoices',
    'depends': ['sale_management', 'account', 'sales_team', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        # 'views/sale_commission_tier_views.xml',
        'views/sale_target_views.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}