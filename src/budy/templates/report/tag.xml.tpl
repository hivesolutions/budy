<?xml version="1.0" encoding="UTF-8"?>
<printing_document name="pickup {{ order.reference }}" font="Arial" font_size="8" text_align="left" width="1016" height="1524">
    <font name="Montserrat" style="bold" url="{{ url_for('static', filename = 'fonts/montserrat-bold.ttf', absolute = True) }}" />
    <font name="Liberation Mono" style="regular" url="{{ url_for('static', filename = 'fonts/liberation-mono-regular.ttf', absolute = True) }}" />
    <font name="Liberation Mono" style="bold" url="{{ url_for('static', filename = 'fonts/liberation-mono-bold.ttf', absolute = True) }}" />
    {% macro line(store) %}{% if store.number %}{{ store.number }} · {% endif %}{{ store.name|upper }}{% endmacro %}
    {% if logo_image %}
        <block x="227" y="227" width="{{ logo_image.width * 10 }}" height="{{ logo_image.height * 10 }}">
            <image text_align="left" source="{{ logo_image.source }}" />
        </block>
    {% endif %}
    <block x="4626" y="261" width="907" height="150">
        <image text_align="right" source="{{ images.budy }}" />
    </block>
    <block x="227" y="590" width="5306" height="182">
        <text font_size="7" font_style="bold">{{ ("Hold in store" if pickup.mode == "reserve" else "Store pickup")|locale(locale)|upper|list|join(" ") }}</text>
    </block>
    <block x="113" y="782" width="5533" height="1871">
        <text font="Montserrat" font_size="{{ 88 if store.code|length > 2 else 100 }}" font_style="bold" text_align="center">{{ store.code }}</text>
    </block>
    <block x="227" y="2682" width="5306" height="286">
        <text font_size="11" font_style="bold" text_align="center">{{ line(store) }}</text>
    </block>
    {% if pickup.mode == "reserve" %}
        <block x="227" y="3050" width="410" height="410">
            <image text_align="left" source="{{ images.store }}" />
        </block>
        <block x="737" y="3061" width="4796" height="260">
            <text font_size="10" font_style="bold">{{ "Held at the pickup store, no shipping"|locale(locale) }}</text>
        </block>
        <block x="737" y="3339" width="4796" height="182">
            <text font_size="7" font_style="bold">{{ line(store) }}</text>
        </block>
    {% else %}
        <block x="227" y="3027" width="1701" height="380">
            <text font="Montserrat" font_size="17" font_style="bold">{{ source.code if source else "-" }}</text>
        </block>
        <block x="227" y="3407" width="2494" height="182">
            <text font_size="7" font_style="bold">{{ line(source) if source else "-" }}</text>
        </block>
        <block x="1729" y="3141" width="2302" height="190">
            <image text_align="left" source="{{ images.arrow }}" />
        </block>
        <block x="3832" y="3027" width="1701" height="380">
            <text font="Montserrat" font_size="17" font_style="bold" text_align="right">{{ store.code }}</text>
        </block>
        <block x="3039" y="3407" width="2494" height="182">
            <text font_size="7" font_style="bold" text_align="right">{{ line(store) }}</text>
        </block>
    {% endif %}
    <block x="227" y="3679" width="5310" height="20">
        <image text_align="left" source="{{ images.rule }}" />
    </block>
    {% if order_barcode %}
        <block x="227" y="3821" width="{{ order_barcode.width * 10 }}" height="{{ order_barcode.height * 10 }}">
            <image text_align="left" source="{{ order_barcode.source }}" />
        </block>
    {% endif %}
    {% set text_x = [975, order_barcode.width * 10 + 335]|max if order_barcode else 975 %}
    {% set text_width = (5533 - slip_barcode.width * 10 - 113 if slip_barcode else 5533) - text_x %}
    <block x="{{ text_x }}" y="3810" width="{{ text_width }}" height="380">
        <text font="Liberation Mono" font_size="15" font_style="bold">{{ order.reference }}</text>
    </block>
    <block x="{{ text_x }}" y="4190" width="{{ text_width }}" height="286">
        <text font_size="11" font_style="bold">{{ (pickup.customer or "-")|upper }}</text>
    </block>
    <block x="{{ text_x }}" y="4479" width="{{ text_width }}" height="156">
        <text font="Liberation Mono" font_size="6">{% if pickup.transfer_code %}{{ ("Transfer %s · ATCUD %s"|locale(locale))|format(pickup.transfer_code, pickup.atcud or "-")|upper }}{% elif pickup.mode == "reserve" %}{{ "Held in store · no shipping"|locale(locale)|upper }}{% else %}{{ "Carried by the shop · no transfer"|locale(locale)|upper }}{% endif %}</text>
    </block>
    {% if slip_barcode %}
        <block x="{{ 5533 - slip_barcode.width * 10 }}" y="3784" width="{{ slip_barcode.width * 10 }}" height="{{ slip_barcode.height * 10 }}">
            <image text_align="left" source="{{ slip_barcode.source }}" />
        </block>
    {% endif %}
    <block x="227" y="4932" width="1701" height="156">
        <text font_size="6" font_style="bold">{{ "Collect by"|locale(locale)|upper }}</text>
    </block>
    <block x="227" y="5091" width="1470" height="360">
        <image text_align="left" source="{{ images.date }}" />
    </block>
    {% for name, label in (("valuable", "Valuable"), ("fragile", "Fragile"), ("dry", "Keep dry"), ("up", "This way up")) %}
        {% set hint_x = 2075 + loop.index0 * 865 %}
        <block x="{{ hint_x }}" y="4932" width="865" height="280">
            <image text_align="center" source="{{ images[name] }}" />
        </block>
        <block x="{{ hint_x }}" y="5255" width="865" height="130">
            <text font_size="5" font_style="bold" text_align="center">{{ label|locale(locale)|upper }}</text>
        </block>
    {% endfor %}
    <block x="227" y="5494" width="5310" height="20">
        <image text_align="left" source="{{ images.rule }}" />
    </block>
    <block x="227" y="5590" width="3402" height="182">
        <text font_size="7" font_style="bold">{% if count > 1 %}{{ ("Contents · %s items · %s units"|locale(locale))|format(count, units)|upper }}{% else %}{{ "Contents · 1 item"|locale(locale)|upper }}{% endif %}</text>
    </block>
    {% for item in items %}
        {% set item_x = 227 + loop.index0 % 2 * 2710 %}
        {% set item_y = 5805 + loop.index0 // 2 * 438 %}
        {% set text_x = [391, item.barcode.width * 10 + 57]|max if item.barcode else 391 %}
        {% if item.barcode %}
            <block x="{{ item_x }}" y="{{ item_y }}" width="{{ item.barcode.width * 10 }}" height="{{ item.barcode.height * 10 }}">
                <image text_align="left" source="{{ item.barcode.source }}" />
            </block>
        {% endif %}
        <block x="{{ item_x + text_x }}" y="{{ item_y - 11 }}" width="{{ 2596 - text_x }}" height="170">
            <text font_size="7" font_style="bold">{{ item.quantity }}× {{ item.description }}{% if item.size %} ({{ item.size }}){% endif %}</text>
        </block>
        <block x="{{ item_x + text_x }}" y="{{ item_y + 159 }}" width="{{ 2596 - text_x }}" height="156">
            <text font="Liberation Mono" font_size="6">{{ item.code or "-" }}</text>
        </block>
    {% endfor %}
    {% if more %}
        <block x="{{ 227 + items|length % 2 * 2710 }}" y="{{ 5805 + items|length // 2 * 438 + 45 }}" width="2596" height="182">
            <text font_size="7" font_style="italic">{{ ("and %s more items, in the order"|locale(locale))|format(more) }}</text>
        </block>
    {% endif %}
</printing_document>
