from django.db import migrations


def create_existing_wallets(apps, schema_editor):
    Parent = apps.get_model("parents", "Parent")
    Wallet = apps.get_model("wallets", "Wallet")
    LedgerAccount = apps.get_model("ledger", "LedgerAccount")
    database = schema_editor.connection.alias

    for parent in Parent.objects.using(database).iterator():
        wallet, _ = Wallet.objects.using(database).get_or_create(
            school_id=parent.school_id,
            parent_id=parent.pk,
            defaults={"currency": "NGN"},
        )
        LedgerAccount.objects.using(database).get_or_create(
            school_id=parent.school_id,
            wallet_id=wallet.pk,
            defaults={
                "parent_id": parent.pk,
                "code": f"WALLET:{wallet.pk}",
                "name": f"Parent wallet {wallet.pk}",
                "kind": "PARENT_WALLET_LIABILITY",
                "currency": "NGN",
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("wallets", "0001_initial"),
        ("ledger", "0003_posting_integrity_guards"),
    ]

    operations = [
        migrations.RunPython(create_existing_wallets, migrations.RunPython.noop)
    ]
