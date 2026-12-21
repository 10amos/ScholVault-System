from rest_framework.routers import DefaultRouter

from apps.accounts.views import SchoolMembershipViewSet

app_name = "accounts"

router = DefaultRouter()
router.register("memberships", SchoolMembershipViewSet, basename="membership")

urlpatterns = router.urls
