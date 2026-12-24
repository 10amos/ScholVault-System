from rest_framework import serializers


class ContactInquirySerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, trim_whitespace=True)
    email = serializers.EmailField(max_length=254)
    organisation = serializers.CharField(max_length=200, trim_whitespace=True)
    role = serializers.ChoiceField(
        choices=(
            "School administrator",
            "Accountant or bursar",
            "Parent or guardian",
            "Other",
        )
    )
    enquiry_type = serializers.ChoiceField(
        choices=(
            "Sales and onboarding",
            "Technical support",
            "Partnership",
            "Product demonstration",
            "General enquiry",
        )
    )
    message = serializers.CharField(max_length=4000, trim_whitespace=True)
    consent = serializers.BooleanField()

    def validate_consent(self, value):
        if not value:
            raise serializers.ValidationError(
                "Consent is required before submitting an enquiry."
            )
        return value
