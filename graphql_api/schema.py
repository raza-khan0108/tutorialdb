import graphene

from app.models import Tag, Tutorial
from taggie.parser import generate_tags

from .types import TagType, TutorialType


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------

class Query(graphene.ObjectType):
    """
    Root query type.  Mirrors all existing REST GET endpoints:

        REST                                   → GraphQL field
        GET /api/tutorials/                    → all_tutorials
        GET /api/tutorials/<tags>/             → tutorials_by_tag
        GET /api/tutorials/<tags>/<category>/  → tutorials_by_tag_and_category
        GET /api/latest/                       → latest_tutorials
        GET /api/tags/                         → all_tags
    """

    # ---- tutorial queries -------------------------------------------------

    all_tutorials = graphene.List(
        TutorialType,
        first=graphene.Int(default_value=10, description="Max number of results to return."),
        offset=graphene.Int(default_value=0, description="Number of results to skip."),
        description="Return all published tutorials, newest-first (paginated).",
    )

    tutorials_by_tag = graphene.List(
        TutorialType,
        tags=graphene.String(required=True, description="Comma-separated tag names, e.g. 'python,django'"),
        first=graphene.Int(default_value=10),
        offset=graphene.Int(default_value=0),
        description="Return published tutorials that have at least one of the given tags.",
    )

    tutorials_by_tag_and_category = graphene.List(
        TutorialType,
        tags=graphene.String(required=True, description="Comma-separated tag names."),
        category=graphene.String(required=True, description="Comma-separated category slugs, e.g. 'article,video'"),
        first=graphene.Int(default_value=10),
        offset=graphene.Int(default_value=0),
        description="Return published tutorials filtered by tags AND category.",
    )

    latest_tutorials = graphene.List(
        TutorialType,
        description="Return the 10 most recently created published tutorials.",
    )

    # ---- tag queries ------------------------------------------------------

    all_tags = graphene.List(
        TagType,
        first=graphene.Int(default_value=100),
        offset=graphene.Int(default_value=0),
        description="Return all tags.",
    )

    # ---- resolvers -------------------------------------------------------

    def resolve_all_tutorials(root, info, first, offset):
        """Mirrors GET /api/tutorials/"""
        return (
            Tutorial.objects
            .filter(publish=True)
            .order_by('id')
            [offset: offset + first]
        )

    def resolve_tutorials_by_tag(root, info, tags, first, offset):
        """Mirrors GET /api/tutorials/<tags>/"""
        tag_list = [t.strip() for t in tags.split(',')]
        return (
            Tutorial.objects
            .filter(tags__name__in=tag_list, publish=True)
            .order_by('id')
            .distinct()
            [offset: offset + first]
        )

    def resolve_tutorials_by_tag_and_category(root, info, tags, category, first, offset):
        """Mirrors GET /api/tutorials/<tags>/<category>/"""
        tag_list = [t.strip() for t in tags.split(',')]
        category_list = [c.strip() for c in category.split(',')]
        return (
            Tutorial.objects
            .filter(tags__name__in=tag_list, category__in=category_list, publish=True)
            .order_by('id')
            .distinct()
            [offset: offset + first]
        )

    def resolve_latest_tutorials(root, info):
        """Mirrors GET /api/latest/"""
        return (
            Tutorial.objects
            .filter(publish=True)
            .order_by('-created_date')[:10]
        )

    def resolve_all_tags(root, info, first, offset):
        """Mirrors GET /api/tags/"""
        return Tag.objects.all().order_by('id')[offset: offset + first]


# ---------------------------------------------------------------------------
# Mutations
# ---------------------------------------------------------------------------

class SubmitTutorial(graphene.Mutation):
    """
    Submit a new tutorial by URL.  Mirrors POST /api/tutorials/.

    The mutation reuses the existing ``taggie.parser.generate_tags`` logic to
    auto-tag the link, so behaviour is identical to the REST endpoint.
    """

    class Arguments:
        link = graphene.String(required=True, description="Full URL of the tutorial.")
        category = graphene.String(
            required=True,
            description="Category slug: article | book | cheatsheet | course | docs | video",
        )

    # Return fields
    success = graphene.Boolean()
    message = graphene.String()
    tutorial = graphene.Field(TutorialType)

    def mutate(root, info, link, category):
        # Validate category
        valid_categories = [c[0] for c in Tutorial.CATEGORIES]
        if category not in valid_categories:
            return SubmitTutorial(
                success=False,
                message=f"Invalid category '{category}'. Valid choices: {', '.join(valid_categories)}",
                tutorial=None,
            )

        # Duplicate check
        if Tutorial.objects.filter(link=link).exists():
            return SubmitTutorial(
                success=True,
                message="Tutorial already exists in the database.",
                tutorial=Tutorial.objects.get(link=link),
            )

        # Auto-generate tags + title via taggie
        tags, title = generate_tags(link)

        if 'other' in tags:
            return SubmitTutorial(
                success=False,
                message="Not a tutorial link — could not determine relevant tags.",
                tutorial=None,
            )

        # Create tutorial
        tutorial_obj = Tutorial.objects.create(
            title=title,
            link=link,
            category=category,
        )

        # Attach tags (create if they don't exist)
        for tag_name in tags:
            Tag.objects.get_or_create(name=tag_name)
        tag_qs = Tag.objects.filter(name__in=tags)
        tutorial_obj.tags.set(tag_qs)

        return SubmitTutorial(
            success=True,
            message="Tutorial submitted successfully! It will be visible once approved.",
            tutorial=tutorial_obj,
        )


class Mutation(graphene.ObjectType):
    submit_tutorial = SubmitTutorial.Field(
        description="Submit a new tutorial by URL. Tags are auto-generated."
    )


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

schema = graphene.Schema(query=Query, mutation=Mutation)
