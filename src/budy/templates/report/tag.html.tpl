<!DOCTYPE html>
<html lang="en">
    <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>{{ title }} - Budy</title>
        <link rel="stylesheet" type="text/css" href="{{ url_for('static', filename = 'css/tag.css') }}" />
    </head>
    <body>
        {% macro line(store) %}{% if store.number %}{{ store.number }} · {% endif %}{{ store.name|upper }}{% endmacro %}
        {% for tag in tags %}
            {% set pickup, order, locale = tag.pickup, tag.order, tag.locale %}
            {% set store, source = tag.store, tag.source %}
            <div class="tag{% if tag.slip_barcode %} tag-slip{% endif %}">
                {% if tag.logo %}<img class="tag-logo" src="{{ tag.logo }}" alt="" />{% endif %}
                <div class="tag-budy">budy<span class="tag-budy-dot"></span></div>
                <div class="tag-text tag-kind">{{ ("Hold in store" if pickup.mode == "reserve" else "Store pickup")|locale(locale)|upper }}</div>
                <div class="tag-text tag-code{% if store.code|length <= 2 %} tag-code-short{% endif %}">{{ store.code }}</div>
                <div class="tag-text tag-store">{{ line(store) }}</div>
                {% if pickup.mode == "reserve" %}
                    <img class="tag-hold-icon" src="{{ url_for('static', filename = 'images/tag/store.svg') }}" alt="" />
                    <div class="tag-text tag-hold">{{ "Held at the pickup store, no shipping"|locale(locale) }}</div>
                    <div class="tag-text tag-hold-store">{{ line(store) }}</div>
                {% else %}
                    <div class="tag-text tag-route-code">{{ source.code if source else "-" }}</div>
                    <div class="tag-text tag-route-name">{{ line(source) if source else "-" }}</div>
                    <img class="tag-arrow" src="{{ url_for('static', filename = 'images/tag/arrow.svg') }}" alt="" />
                    <div class="tag-text tag-route-code tag-route-to">{{ store.code }}</div>
                    <div class="tag-text tag-route-name tag-route-to">{{ line(store) }}</div>
                {% endif %}
                <div class="tag-rule tag-rule-order"></div>
                {% if tag.order_barcode %}
                    {% set size = "%.2fmm"|format(tag.order_barcode.size * 0.7056) %}
                    <div class="tag-order-code" style="height: {{ size }}; width: {{ size }};">{{ tag.order_barcode.svg|safe }}</div>
                {% endif %}
                {% set left = "%.2fmm"|format([17.2, tag.order_barcode.size * 0.7056 + 5.9]|max if tag.order_barcode else 17.2) %}
                <div class="tag-text tag-reference" style="left: {{ left }};">{{ order.reference }}</div>
                <div class="tag-text tag-customer" style="left: {{ left }};">{{ (pickup.customer or "-")|upper }}</div>
                <div class="tag-text tag-travel" style="left: {{ left }};">{% if pickup.transfer_code %}{{ ("Transfer %s · ATCUD %s"|locale(locale))|format(pickup.transfer_code, pickup.atcud or "-")|upper }}{% elif pickup.mode == "reserve" %}{{ "Held in store · no shipping"|locale(locale)|upper }}{% else %}{{ "Carried by the shop · no transfer"|locale(locale)|upper }}{% endif %}</div>
                {% if tag.slip_barcode %}
                    {% set size = "%.2fmm"|format(tag.slip_barcode.size * 0.3528) %}
                    <div class="tag-slip-code" style="height: {{ size }}; width: {{ size }};">{{ tag.slip_barcode.svg|safe }}</div>
                {% endif %}
                <div class="tag-text tag-collect">{{ "Collect by"|locale(locale)|upper }}</div>
                <img class="tag-date" src="{{ url_for('static', filename = 'images/tag/date.svg') }}" alt="" />
                <ul class="tag-hints">
                    {% for name, label in (("valuable", "Valuable"), ("fragile", "Fragile"), ("dry", "Keep dry"), ("up", "This way up")) %}
                        <li class="tag-hint">
                            <img class="tag-hint-icon" src="{{ url_for('static', filename = 'images/tag/' + name + '.svg') }}" alt="" />
                            <span class="tag-hint-name">{{ label|locale(locale)|upper }}</span>
                        </li>
                    {% endfor %}
                </ul>
                <div class="tag-rule tag-rule-contents"></div>
                <div class="tag-text tag-contents">{% if tag.count > 1 %}{{ ("Contents · %s items · %s units"|locale(locale))|format(tag.count, tag.units)|upper }}{% else %}{{ "Contents · 1 item"|locale(locale)|upper }}{% endif %}</div>
                <ul class="tag-items">
                    {% for item in tag["items"] %}
                        <li class="tag-item">
                            {% if item.barcode %}
                                {% set size = "%.2fmm"|format(item.barcode.size * 0.3528) %}
                                <div class="tag-item-code" style="height: {{ size }}; width: {{ size }};">{{ item.barcode.svg|safe }}</div>
                            {% endif %}
                            {% set left = "%.2fmm"|format([6.9, item.barcode.size * 0.3528 + 1]|max if item.barcode else 6.9) %}
                            <div class="tag-text tag-item-name" style="left: {{ left }};">{{ item.quantity }}× {{ item.description }}{% if item.size %} ({{ item.size }}){% endif %}</div>
                            <div class="tag-text tag-item-value" style="left: {{ left }};">{{ item.code|default("-", True) }}</div>
                        </li>
                    {% endfor %}
                    {% if tag.more %}
                        <li class="tag-item tag-more">{{ ("and %s more items, in the order"|locale(locale))|format(tag.more) }}</li>
                    {% endif %}
                </ul>
            </div>
        {% endfor %}
    </body>
</html>
