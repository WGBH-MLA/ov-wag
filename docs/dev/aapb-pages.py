#!/bin/env python

# This script exports all AAPB pages to a CSV file
#
# id, title, type, url, number of children

from wagtail.models import Page
from csv import DictWriter
from aapb_collections.models import AAPBCollection
from aapb_exhibits.models import AAPBExhibit

aapb = Page.objects.get(title="AAPB")

children = list(aapb.get_children())

SITE = 'https://ov-wag-pr-258.dev.wgbh-mla.org/admin'

pages = []
for child in children:
    if type(child.specific) is AAPBCollection:
        cover_image = bool(child.aapbcollection.cover_image)
        hero_image = bool(child.aapbcollection.hero_image)
    if type(child.specific) is AAPBExhibit:
        cover_image = bool(child.aapbexhibit.cover_image)
        hero_image = bool(child.aapbexhibit.hero_image)
    pages.append(
        {
            'id': child.id,
            'title': child.title,
            'type': child.page_type_display_name,
            'url': f'{SITE}/pages/{child.id}/edit/',
            'children': child.get_children_count(),
            'cover_image': cover_image,
            'hero_image': hero_image,
        }
    )
    for grandchild in child.get_children():
        if type(grandchild.specific) is AAPBCollection:
            cover_image = bool(grandchild.aapbcollection.cover_image)
            hero_image = bool(grandchild.aapbcollection.hero_image)
            pages.append(
                {
                    'id': grandchild.id,
                    'title': grandchild.title,
                    'type': grandchild.page_type_display_name,
                    'url': f'{SITE}/pages/{grandchild.id}/edit/',
                    'cover_image': cover_image,
                    'hero_image': hero_image,
                }
            )

with open('aapb-pages.csv', 'w') as f:
    writer = DictWriter(
        f,
        fieldnames=[
            'id',
            'title',
            'type',
            'children',
            'url',
            'cover_image',
            'hero_image',
        ],
    )
    writer.writeheader()
    for page in pages:
        writer.writerow(page)
