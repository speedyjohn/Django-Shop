"""HTTP views for the cart app.

All endpoints require authentication; a cart is implicitly created on
first access so clients never need a separate ``POST /cart/`` call.
"""

from __future__ import annotations

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cart.serializers import (
    CartAddItemInputSerializer,
    CartItemOutputSerializer,
    CartOutputSerializer,
    CartUpdateItemInputSerializer,
)
from apps.cart.services import (
    cart_add_item,
    cart_clear,
    cart_get_or_create,
    cart_remove_item,
    cart_update_item_quantity,
)


class CartView(APIView):
    """``GET /cart/`` — fetch current user's cart.

    ``DELETE /cart/`` — clear every item.
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(tags=["cart"], responses={200: CartOutputSerializer})
    def get(self, request: Request) -> Response:
        cart = cart_get_or_create(user=request.user)
        return Response(CartOutputSerializer(cart).data)

    @extend_schema(tags=["cart"], responses={204: OpenApiResponse(description="Cart emptied.")})
    def delete(self, request: Request) -> Response:
        cart_clear(user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CartItemsView(APIView):
    """``POST /cart/items/`` — add or increment an item."""

    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["cart"],
        request=CartAddItemInputSerializer,
        responses={201: CartItemOutputSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = CartAddItemInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = cart_add_item(
            user=request.user,
            product_id=serializer.validated_data["product_id"],
            quantity=serializer.validated_data["quantity"],
        )
        return Response(
            CartItemOutputSerializer(item).data,
            status=status.HTTP_201_CREATED,
        )


class CartItemDetailView(APIView):
    """``PATCH /cart/items/{id}/`` — change quantity.

    ``DELETE /cart/items/{id}/`` — remove from cart.
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(
        tags=["cart"],
        request=CartUpdateItemInputSerializer,
        responses={200: CartItemOutputSerializer},
    )
    def patch(self, request: Request, pk: str) -> Response:
        serializer = CartUpdateItemInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = cart_update_item_quantity(
            user=request.user,
            item_id=pk,
            quantity=serializer.validated_data["quantity"],
        )
        return Response(CartItemOutputSerializer(item).data)

    @extend_schema(tags=["cart"], responses={204: OpenApiResponse(description="Item removed.")})
    def delete(self, request: Request, pk: str) -> Response:
        cart_remove_item(user=request.user, item_id=pk)
        return Response(status=status.HTTP_204_NO_CONTENT)
