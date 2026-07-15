from django.contrib import admin
from .models import CashRegister, CashSession, CashMovement


class CashMovementInline(admin.TabularInline):
    model = CashMovement
    extra = 0
    readonly_fields = ('movement_type', 'amount', 'reason', 'user', 'created_at')


@admin.register(CashRegister)
class CashRegisterAdmin(admin.ModelAdmin):
    list_display = ('name', 'branch', 'is_active')
    list_filter = ('branch__company', 'branch', 'is_active')
    search_fields = ('name',)


@admin.register(CashSession)
class CashSessionAdmin(admin.ModelAdmin):
    list_display = ('cash_register', 'user', 'opened_at', 'closed_at', 'initial_amount', 'expected_amount', 'counted_amount', 'difference', 'status')
    list_filter = ('status', 'cash_register__branch__company')
    search_fields = ('user__username', 'cash_register__name')
    readonly_fields = ('opened_at', 'closed_at')
    inlines = [CashMovementInline]
    ordering = ('-opened_at',)


@admin.register(CashMovement)
class CashMovementAdmin(admin.ModelAdmin):
    list_display = ('cash_session', 'movement_type', 'amount', 'user', 'created_at')
    list_filter = ('movement_type',)
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)
