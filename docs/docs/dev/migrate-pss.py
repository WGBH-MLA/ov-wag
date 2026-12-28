import django
from os import environ as env

env['DJANGO_SETTINGS_MODULE'] = 'ov_wag.settings.production'

django.setup()
from wagtail.models import Page

aapb = Page.objects.get(title="AAPB")

import json
import re
from datetime import timedelta
from functools import cache

import requests
from django.core.files.base import ContentFile
from wagtail.documents.models import Document
from wagtail.images.models import Image

from aapb_collections.models import AAPBCollection
from aapb_exhibits.models import AAPBExhibit
from aapb_pss.models import (
    AAPBPrimarySourceSet,
    AAPBPssRelatedCollection,
    AAPBPssRelatedExhibit,
    AAPBPssRelatedPrimarySourceSet,
)
from authors.models import AAPBPssAuthorsOrderable, Author
from cmless.models import PrimarySourceSet
from cmless.parse import markdownify, parse_cmless_thumbnail


def markdownify_lines(text: str) -> str:
    """
    Converts markdown text to HTML, keeping single newlines as line breaks.
    Clip descriptions end with a citation whose lines are separated by single
    newlines.
    """
    from markdown import markdown

    return str(markdown(text, extensions=['nl2br']))


def clean_title(title: str) -> str:
    return title.replace('<em>', '').replace('</em>', '').replace('*', '')


_images: dict[str, Image] = {}


def download_image(
    url: str, title: str | None = None, alt: str | None = None
) -> Image | None:
    # Many clips share placeholder thumbnails, so only download each URL once
    if url in _images:
        return _images[url]
    filename = url.split('/')[-1]
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"Failed to download image from {url}: {e}")
        return None
    image = Image(
        file=ContentFile(response.content, name=filename),
        title=(title or filename)[:255],
        description=alt[:255] if alt else '',
    )
    image.save()
    _images[url] = image
    return image


def download_document(url: str, title: str) -> Document | None:
    filename = url.split('/')[-1]
    try:
        response = requests.get(url, timeout=60)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"Failed to download document from {url}: {e}")
        return None
    document = Document(
        file=ContentFile(response.content, name=filename), title=title[:255]
    )
    document.save()
    return document


def parse_cliptime(cliptime: str | None) -> dict[str, timedelta]:
    """
    Parses a cmless clip time, "start,end" in seconds, e.g. "1358.6,1513"
    """
    if not cliptime:
        return {}
    start, end = (timedelta(seconds=float(seconds)) for seconds in cliptime.split(','))
    return {'start_time': start, 'end_time': end}


def create_source(clip: PrimarySourceSet) -> tuple[str, dict]:
    """
    Creates a records block for a clip
    """
    description = markdownify_lines(clip.introduction) if clip.introduction else ''
    source = {
        'title': markdownify(clip.title),
        'description': description,
        'guids': clip.guid,
        **parse_cliptime(clip.cliptime),
    }
    if clip.thumbnail:
        thumbnail = parse_cmless_thumbnail(clip.thumbnail)[0]
        image = download_image(
            thumbnail['url'], title=clean_title(clip.title), alt=thumbnail['title']
        )
        if image:
            source['thumbnail'] = {
                'image': image,
                'decorative': False,
                'alt_text': thumbnail['title'],
            }
    return ('records', source)


def unique_slug(slug: str) -> str:
    # A page's slug must be unique among its siblings, and some sets share a slug
    # with an exhibit or collection (e.g. black-power)
    if aapb.get_children().filter(slug=slug).exists():
        return f'{slug}-pss'
    return slug


def create_authors(author: str | None) -> list[AAPBPssAuthorsOrderable]:
    """Turns 'Name, Title, Affiliation' into an Author with name and title"""
    name, _, title = (author or '').partition(',')
    name = name.strip()
    if not name:
        return []
    author_obj, created = Author.objects.get_or_create(
        name=name, defaults={'title': ' '.join(title.split())}
    )
    return [AAPBPssAuthorsOrderable(author=author_obj)]


def create_pss_page(pss: PrimarySourceSet) -> AAPBPrimarySourceSet:
    title = clean_title(pss.title)
    fields = {}
    if pss.cover:
        fields['cover_image'] = download_image(pss.cover, title=title, alt=title)
    if pss.pdflink:
        fields['pdf_document'] = download_document(
            pss.pdflink, title=f'{title} Teaching Tips'
        )

    page = AAPBPrimarySourceSet(
        title=title,
        slug=unique_slug(pss.slug),
        subjects=markdownify(pss.subjects) if pss.subjects else '',
        introduction=markdownify(pss.introduction) if pss.introduction else '',
        teaching_tips=markdownify(pss.teachingtips) if pss.teachingtips else '',
        additional_resources=(
            markdownify(pss.additionalresources) if pss.additionalresources else ''
        ),
        references=markdownify(pss.references) if pss.references else '',
        sources=[create_source(clip) for clip in pss.children or []],
        **fields,
    )
    aapb.add_child(instance=page)
    page.authors.set(create_authors(pss.author))
    page.save()
    return page


def parse_related(youmayalsolike: str | None) -> list[tuple[str, str]]:
    """
    Parses a cmless "you may also like" list into (type, slug) pairs.

    Expected format:
        - special collection,ucla-inthelife
        - exhibit,black-power
        - primary source set,watergate
    """
    if not youmayalsolike:
        return []
    return re.findall(r'^-\s*([^,]+?)\s*,\s*(.+?)\s*$', youmayalsolike, re.MULTILINE)


@cache
def collection_titles() -> dict[str, str]:
    # Collection pages are slugged from their titles, not their cmless slugs
    try:
        with open('collections.json') as f:
            return {c['Slug']: clean_title(c['Title']) for c in json.load(f)}
    except FileNotFoundError:
        return {}


def find_related(kind: str, slug: str, pss_pages: dict[str, AAPBPrimarySourceSet]):
    if kind == 'exhibit':
        return AAPBExhibit.objects.child_of(aapb).filter(slug=slug).first()
    if kind == 'special collection':
        collections = AAPBCollection.objects.child_of(aapb)
        if slug in collection_titles():
            return collections.filter(title=collection_titles()[slug]).first()
        return collections.filter(slug=slug).first()
    if kind == 'primary source set':
        return pss_pages.get(slug)


# cmless type -> (orderable model, orderable field for the related page, relation)
RELATED_ITEMS = {
    'exhibit': (AAPBPssRelatedExhibit, 'exhibit', 'other_exhibits'),
    'special collection': (
        AAPBPssRelatedCollection,
        'collection',
        'other_collections',
    ),
    'primary source set': (AAPBPssRelatedPrimarySourceSet, 'pss', 'other_pss'),
}


def link_related(
    page: AAPBPrimarySourceSet,
    youmayalsolike: str | None,
    pss_pages: dict[str, AAPBPrimarySourceSet],
):
    items = {kind: [] for kind in RELATED_ITEMS}
    for kind, slug in parse_related(youmayalsolike):
        related = find_related(kind, slug, pss_pages)
        if not related:
            print(f"  Could not find related {kind}: {slug}")
            continue
        model, field, _ = RELATED_ITEMS[kind]
        items[kind].append(model(**{field: related}, sort_order=len(items[kind])))

    for kind, (_, _, relation) in RELATED_ITEMS.items():
        getattr(page, relation).set(items[kind])


if __name__ == '__main__':
    with open('pss.json') as f:
        source_sets = [PrimarySourceSet(**item) for item in json.load(f)]

    pss_pages = {}
    for pss in source_sets:
        page = (
            AAPBPrimarySourceSet.objects.child_of(aapb)
            .filter(title=clean_title(pss.title))
            .first()
        )
        if page:
            print(f"Skipping existing primary source set: {pss.title}")
        else:
            print(f"Creating primary source set: {pss.title}")
            page = create_pss_page(pss)
        pss_pages[pss.slug] = page

    # Related sets can only be linked once all of the sets exist
    for pss in source_sets:
        print(f"Linking related items: {pss.title}")
        page = pss_pages[pss.slug]
        link_related(page, pss.youmayalsolike, pss_pages)
        page.save_revision().publish()
