import logging
import smtplib

from django.core.exceptions import ImproperlyConfigured
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.notifications.serializers import ContactInquirySerializer
from apps.notifications.services import send_contact_inquiry

logger = logging.getLogger(__name__)


class ContactInquiryView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "contact"

    def post(self, request):
        serializer = ContactInquirySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            data = serializer.validated_data
            sent = send_contact_inquiry(
                name=data["name"],
                email=data["email"],
                organisation=data["organisation"],
                role=data["role"],
                enquiry_type=data["enquiry_type"],
                message=data["message"],
            )
        except ImproperlyConfigured:
            logger.error("Contact enquiry recipient is not configured.")
            return Response(
                {"detail": "Enquiry delivery is temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except (OSError, smtplib.SMTPException) as exc:
            logger.error(
                "Contact enquiry delivery failed (%s).",
                type(exc).__name__,
            )
            return Response(
                {"detail": "Unable to deliver your enquiry right now."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if sent != 1:
            logger.error("Email backend did not accept the contact enquiry.")
            return Response(
                {"detail": "Unable to deliver your enquiry right now."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {"detail": "Your enquiry has been sent."},
            status=status.HTTP_202_ACCEPTED,
        )
