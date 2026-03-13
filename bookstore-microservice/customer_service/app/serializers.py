from rest_framework import serializers
from .models import Customer, FullName, Address


class FullNameSerializer(serializers.ModelSerializer):
    class Meta:
        model = FullName
        fields = ['id', 'first_name', 'last_name']


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = ['id', 'street', 'city', 'district', 'zip_code']


class CustomerSerializer(serializers.ModelSerializer):
    full_name = FullNameSerializer(required=False, allow_null=True)
    address = AddressSerializer(required=False, allow_null=True)

    class Meta:
        model = Customer
        fields = ['id', 'name', 'email', 'password', 'phone', 'full_name', 'address', 'created_at']
        extra_kwargs = {'password': {'write_only': True}}

    def create(self, validated_data):
        fn_data = validated_data.pop('full_name', None)
        addr_data = validated_data.pop('address', None)

        if fn_data:
            fn_obj = FullName.objects.create(**fn_data)
            validated_data['full_name'] = fn_obj

        if addr_data:
            addr_obj = Address.objects.create(**addr_data)
            validated_data['address'] = addr_obj

        return Customer.objects.create(**validated_data)

    def update(self, instance, validated_data):
        fn_data = validated_data.pop('full_name', None)
        addr_data = validated_data.pop('address', None)

        if fn_data:
            if instance.full_name:
                for k, v in fn_data.items():
                    setattr(instance.full_name, k, v)
                instance.full_name.save()
            else:
                instance.full_name = FullName.objects.create(**fn_data)

        if addr_data:
            if instance.address:
                for k, v in addr_data.items():
                    setattr(instance.address, k, v)
                instance.address.save()
            else:
                instance.address = Address.objects.create(**addr_data)

        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save()
        return instance