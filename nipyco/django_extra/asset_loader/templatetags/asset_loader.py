from django import template

from ..asset_loader import AssetLoader

register = template.Library()


@register.simple_tag
def load_block_assets(*files, is_deferred: bool = True):
    loader = AssetLoader(is_deferred=is_deferred)
    for file in files:
        loader.add_asset(file)
    return loader.get_combined_script()
