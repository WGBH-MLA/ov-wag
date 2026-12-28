from typing import ClassVar
from django.db import models
from wagtail_headless_preview.models import HeadlessMixin
from ov_collections.blocks import AAPBRecordsBlock
from modelcluster.fields import ParentalKey
from wagtail.admin.panels import FieldPanel, InlinePanel, MultiFieldPanel
from rest_framework.fields import Field
from wagtail.api import APIField
from wagtail.api.utils import get_full_url
from wagtail.images.api.fields import ImageRenditionField
from wagtail.fields import RichTextField, StreamField
from wagtail.models import Orderable, Page
from wagtail.search import index


class DocumentUrlField(Field):
    """Serializes a document foreign key as its full download URL."""

    def to_representation(self, document):
        return get_full_url(self.context['request'], document.url)


class AAPBPrimarySourceSet(HeadlessMixin, Page):
    """
    AAPB PSS model
    """

    class Meta:
        verbose_name = 'AAPB Primary Source Set'
        verbose_name_plural = 'AAPB Primary Source Sets'

    parent_page_types: ClassVar[list[str]] = [
        'home.AAPBHomePage',
        'aapb_pss.AAPBPrimarySourceSet',
    ]
    subpage_types: ClassVar[list[str]] = ['aapb_pss.AAPBPrimarySourceSet']

    # Fields
    cover_image = models.ForeignKey(
        'wagtailimages.Image',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='+',
    )

    featured = models.BooleanField(default=False)

    subjects = RichTextField(blank=True)

    pdf_document = models.ForeignKey(
        'wagtaildocs.Document',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='+',
        help_text='Downloadable teaching-tips PDF.',
    )

    introduction = RichTextField(blank=True)

    teaching_tips = RichTextField(
        blank=True,
        help_text='Background info, essential question, discussion questions, and classroom activities.',  # noqa: E501
    )

    additional_resources = RichTextField(blank=True)
    references = RichTextField(blank=True)

    sources = StreamField(
        [
            ('records', AAPBRecordsBlock(icon='doc-full-inverse')),
        ],
        help_text='Featured sources in the Source Set',
        blank=True,
    )
    search_fields: ClassVar[list[index.SearchField]] = [
        *Page.search_fields,
        index.FilterField('featured'),
        index.RelatedFields(
            'authors', [index.RelatedFields('author', [index.SearchField('name')])]
        ),
        index.SearchField('subjects'),
    ]

    # Panels

    content_panels: ClassVar[list[FieldPanel]] = [
        *Page.content_panels,
        MultiFieldPanel(
            [
                FieldPanel('cover_image', heading='Cover Image'),
                InlinePanel('authors', heading='Author(s)'),
                FieldPanel('subjects', heading='Subjects'),
                FieldPanel('pdf_document', heading='Teaching Tips PDF'),
                FieldPanel('introduction', heading='Introduction & Context'),
            ],
            heading='Introduction & Context',
        ),
        MultiFieldPanel(
            [FieldPanel('sources')],
            heading='Sources',
        ),
        MultiFieldPanel(
            [FieldPanel('teaching_tips', heading='Teaching Tips')],
            heading='Teaching Tips',
        ),
        MultiFieldPanel(
            [
                FieldPanel('additional_resources', heading='Additional Resources'),
                FieldPanel('references', heading='References'),
                MultiFieldPanel(
                    [
                        InlinePanel('other_exhibits', heading='Other Exhibits'),
                        InlinePanel('other_collections', heading='Other Collections'),
                        InlinePanel('other_pss', heading='Other Primary Source Sets'),
                    ],
                    heading='You May Also Like',
                ),
            ],
            heading='Additional Content',
        ),
    ]

    promote_panels: ClassVar[list[FieldPanel]] = [
        FieldPanel(
            'featured',
            heading='Featured Primary Source Set',
            help_text='Featured primary source sets will be displayed on the home page, and as "other primary source sets" on other primary source set pages.',  # noqa: E501
        ),
        *Page.promote_panels,
    ]

    # API

    api_fields: ClassVar[list[APIField]] = [
        APIField('title'),
        APIField(
            'cover_image',
            serializer=ImageRenditionField('max-1920x1080'),
        ),
        APIField(
            'cover_thumb',
            serializer=ImageRenditionField('fill-400x400', source='cover_image'),
        ),
        APIField('authors'),
        APIField('introduction'),
        APIField('teaching_tips'),
        APIField('pdf_link', serializer=DocumentUrlField(source='pdf_document')),
        APIField('additional_resources'),
        APIField('references'),
        APIField('other_exhibits'),
        APIField('other_collections'),
        APIField('other_pss'),
        APIField('sources'),
    ]


class AAPBPssRelatedExhibit(Orderable):
    page = ParentalKey(
        'aapb_pss.AAPBPrimarySourceSet', related_name='other_exhibits', null=True
    )
    exhibit = models.ForeignKey(
        'aapb_exhibits.AAPBExhibit',
        blank=False,
        null=False,
        on_delete=models.CASCADE,
    )


class AAPBPssRelatedCollection(Orderable):
    page = ParentalKey(
        'aapb_pss.AAPBPrimarySourceSet', related_name='other_collections', null=True
    )
    collection = models.ForeignKey(
        'aapb_collections.AAPBCollection',
        blank=False,
        null=False,
        on_delete=models.CASCADE,
    )


class AAPBPssRelatedPrimarySourceSet(Orderable):
    page = ParentalKey(
        'aapb_pss.AAPBPrimarySourceSet', related_name='other_pss', null=True
    )
    pss = models.ForeignKey(
        'aapb_pss.AAPBPrimarySourceSet',
        blank=False,
        null=False,
        on_delete=models.CASCADE,
    )
