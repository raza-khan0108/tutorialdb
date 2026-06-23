import graphene
from graphene_django import DjangoObjectType

from app.models import Tag, Tutorial


class TagType(DjangoObjectType):
    """GraphQL type for the Tag model."""

    class Meta:
        model = Tag
        fields = ('id', 'name', 'description', 'created_date')


class TutorialType(DjangoObjectType):
    """GraphQL type for the Tutorial model."""

    class Meta:
        model = Tutorial
        fields = ('id', 'title', 'link', 'tags', 'category', 'created_date', 'publish')
