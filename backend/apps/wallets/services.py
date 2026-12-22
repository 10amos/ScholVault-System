from django.db import transaction

from apps.wallets.models import Wallet


@transaction.atomic
def ensure_parent_wallet(parent):
    wallet, _ = Wallet.objects.get_or_create(
        school=parent.school,
        parent=parent,
        defaults={"currency": "NGN"},
    )
    wallet.full_clean()
    from apps.ledger.services import get_wallet_account

    get_wallet_account(wallet)
    return wallet
