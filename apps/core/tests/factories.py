from decimal import Decimal

import factory
from factory.django import DjangoModelFactory

from apps.core.models import City, Hub, PickupPoint, Zone


class CityFactory(DjangoModelFactory):
    class Meta:
        model = City

    division = "dhaka"
    name = factory.Sequence(lambda n: f"City {n}")
    slug = factory.Sequence(lambda n: f"city-{n}")


class HubFactory(DjangoModelFactory):
    class Meta:
        model = Hub

    city = factory.SubFactory(CityFactory)
    name = factory.Sequence(lambda n: f"Hub {n}")
    slug = factory.Sequence(lambda n: f"hub-{n}")


class ZoneFactory(DjangoModelFactory):
    class Meta:
        model = Zone

    city = factory.SubFactory(CityFactory)
    hub = factory.SubFactory(HubFactory, city=factory.SelfAttribute("..city"))
    name = factory.Sequence(lambda n: f"Zone {n}")
    delivery_fee = Decimal("100.00")


class PickupPointFactory(DjangoModelFactory):
    class Meta:
        model = PickupPoint

    city = factory.SubFactory(CityFactory)
    hub = factory.SubFactory(HubFactory, city=factory.SelfAttribute("..city"))
    name = factory.Sequence(lambda n: f"Pickup {n}")
