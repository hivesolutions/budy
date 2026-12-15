<?xml version="1.0" encoding="UTF-8"?>
<printing_document name="pickup {{ order.reference }}" font="Calibri" font_size="9" text_align="left" width="1000" height="1500">
    <block x="227" y="227" width="5215" height="230">
        <text font_size="8" font_style="bold">{% if pickup.mode == "reserve" %}HOLD IN STORE{% else %}STORE PICKUP{% endif %}</text>
    </block>
    <block x="227" y="482" width="5215" height="260">
        <text font_size="11" font_style="bold">{% if pickup.mode == "reserve" %}AT {{ pickup.store.name }}{% else %}FROM {{ pickup.source.name if pickup.source else "-" }}{% endif %}</text>
    </block>
    <block x="227" y="765" width="5215" height="260">
        <text font_size="11" font_style="bold">{% if pickup.mode == "reserve" %}FOR {{ order.reference }}{% else %}TO {{ pickup.store.name }}{% endif %}</text>
    </block>
    {% set order_y = 1134 %}
    {% if pickup.transfer_code %}
        {% if transfer_barcode %}
            <block x="227" y="1134" width="5215" height="600">
                <image text_align="center" source="{{ transfer_barcode }}" />
            </block>
        {% endif %}
        <block x="227" y="1790" width="5215" height="260">
            <text text_align="center" font_size="12" font_style="bold">{{ pickup.transfer_code }}</text>
        </block>
        <block x="227" y="2070" width="5215" height="230">
            <text text_align="center" font_size="8">SLIP {{ pickup.transport_slip or "-" }} · ATCUD {{ pickup.atcud or "-" }}</text>
        </block>
        {% set order_y = 2410 %}
    {% endif %}
    {% if order_barcode %}
        <block x="227" y="{{ order_y }}" width="5215" height="600">
            <image text_align="center" source="{{ order_barcode }}" />
        </block>
    {% endif %}
    <block x="227" y="{{ order_y + 656 }}" width="5215" height="260">
        <text text_align="center" font_size="12" font_style="bold">{{ order.reference }}</text>
    </block>
    <block x="227" y="{{ order_y + 1000 }}" width="5215" height="230">
        <text font_size="8" font_style="bold">CONTENTS · {{ items|length }}</text>
    </block>
    {% for item in items[:5] %}
        {% set item_y = order_y + 1280 + loop.index0 * 900 %}
        <block x="227" y="{{ item_y }}" width="5215" height="230">
            <text font_size="8">{{ item.quantity|int }} x {{ item.description }}{% if item.size %} ({{ item.size }}){% endif %}</text>
        </block>
        {% if item.barcode %}
            <block x="227" y="{{ item_y + 220 }}" width="5215" height="360">
                <image text_align="left" source="{{ item.barcode }}" />
            </block>
        {% endif %}
        <block x="227" y="{{ item_y + 600 }}" width="5215" height="210">
            <text font_size="7">{{ item.code or "-" }}</text>
        </block>
    {% endfor %}
    {% if items|length > 5 %}
        <block x="227" y="{{ order_y + 1280 + 5 * 900 }}" width="5215" height="230">
            <text font_size="8">and {{ items|length - 5 }} more</text>
        </block>
    {% endif %}
</printing_document>
