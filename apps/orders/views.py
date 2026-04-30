"""HTTP views for the orders app."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.orders.selectors import (
    order_get_by_id,
    order_get_for_user,
    order_list_all,
    order_list_for_user,
)
from apps.orders.serializers import (
    OrderAdminStatusUpdateInputSerializer,
    OrderCreateInputSerializer,
    OrderOutputSerializer,
)
from apps.orders.services import (
    order_cancel,
    order_change_status_admin,
    order_create_from_cart,
    order_pay,
)
from core.exceptions import NotFoundError
from core.pagination import StandardPageNumberPagination
from core.permissions import IsAdmin


# =========================================================================== #
# Customer-facing
# =========================================================================== #
class OrderListCreateView(APIView):
    """``GET /orders/`` — list current user's orders.

    ``POST /orders/`` — create an order from the cart.
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(tags=["orders"], responses={200: OrderOutputSerializer(many=True)})
    def get(self, request: Request) -> Response:
        queryset = order_list_for_user(user=request.user)
        paginator = StandardPageNumberPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = OrderOutputSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    @extend_schema(
        tags=["orders"],
        request=OrderCreateInputSerializer,
        responses={201: OrderOutputSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = OrderCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = order_create_from_cart(
            user=request.user,
            shipping=dict(serializer.validated_data),
        )
        return Response(
            OrderOutputSerializer(order).data,
            status=status.HTTP_201_CREATED,
        )


class OrderDetailView(APIView):
    """``GET /orders/{id}/``."""

    permission_classes = (IsAuthenticated,)

    @extend_schema(tags=["orders"], responses={200: OrderOutputSerializer})
    def get(self, request: Request, pk: str) -> Response:
        order = order_get_for_user(order_id=pk, user=request.user)
        if order is None:
            raise NotFoundError(
                "Order not found.",
                code="ORDER_NOT_FOUND",
                details={"order_id": str(pk)},
            )
        return Response(OrderOutputSerializer(order).data)


class OrderPayView(APIView):
    """``POST /orders/{id}/pay/`` — NEW → PAID (stub)."""

    permission_classes = (IsAuthenticated,)

    @extend_schema(tags=["orders"], request=None, responses={200: OrderOutputSerializer})
    def post(self, request: Request, pk: str) -> Response:
        order = order_pay(user=request.user, order_id=pk)
        return Response(OrderOutputSerializer(order).data)


class OrderCancelView(APIView):
    """``POST /orders/{id}/cancel/`` — NEW/PAID → CANCELLED."""

    permission_classes = (IsAuthenticated,)

    @extend_schema(tags=["orders"], request=None, responses={200: OrderOutputSerializer})
    def post(self, request: Request, pk: str) -> Response:
        order = order_cancel(user=request.user, order_id=pk)
        return Response(OrderOutputSerializer(order).data)


# =========================================================================== #
# Admin
# =========================================================================== #
class AdminOrderListView(APIView):
    permission_classes = (IsAdmin,)

    @extend_schema(tags=["orders-admin"], responses={200: OrderOutputSerializer(many=True)})
    def get(self, request: Request) -> Response:
        queryset = order_list_all()
        paginator = StandardPageNumberPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = OrderOutputSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AdminOrderDetailView(APIView):
    permission_classes = (IsAdmin,)

    def _get(self, pk: str):
        order = order_get_by_id(order_id=pk)
        if order is None:
            raise NotFoundError(
                "Order not found.",
                code="ORDER_NOT_FOUND",
                details={"order_id": str(pk)},
            )
        return order

    @extend_schema(tags=["orders-admin"], responses={200: OrderOutputSerializer})
    def get(self, request: Request, pk: str) -> Response:
        return Response(OrderOutputSerializer(self._get(pk)).data)

    @extend_schema(
        tags=["orders-admin"],
        request=OrderAdminStatusUpdateInputSerializer,
        responses={200: OrderOutputSerializer},
    )
    def patch(self, request: Request, pk: str) -> Response:
        serializer = OrderAdminStatusUpdateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = order_change_status_admin(
            order=self._get(pk),
            new_status=serializer.validated_data["status"],
        )
        return Response(OrderOutputSerializer(order).data)
