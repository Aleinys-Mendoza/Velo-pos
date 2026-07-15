def demo_context(request):
    """
    Context processor que agrega información de demo a todos los templates.
    Permite mostrar el banner de demo y verificar estado de expiración.
    """
    if not request.user.is_authenticated:
        return {}

    company = getattr(request.user, 'company', None)
    if company is None:
        return {}

    if not company.is_demo:
        return {}

    return {
        'demo_company': company,
        'demo_is_expired': company.is_expired,
        'demo_days_left': company.days_until_expiry,
    }
