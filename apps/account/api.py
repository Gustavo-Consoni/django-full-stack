from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.generics import UpdateAPIView
from rest_framework.permissions import IsAuthenticated
from apps.account.serializers import UserSerializer
from apps.billing.models import Subscription
from apps.billing.serializers import SubscriptionCreateSerializer


class ProfileData(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "user": UserSerializer(
                request.user,
            ).data,
            "subscription": SubscriptionCreateSerializer(
                Subscription.objects
                .filter(customer__user=request.user)
                .select_related("plan")
                .last(),
            ).data,
        }, status=status.HTTP_200_OK)


class ProfileUpdate(UpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user
