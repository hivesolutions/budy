<!DOCTYPE html>
<html lang="en">
    <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>{{ title }} - Budy</title>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
        <link rel="stylesheet" type="text/css" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&display=swap" />
        <link rel="stylesheet" type="text/css" href="{{ url_for('static', filename = 'css/tag.css') }}" />
    </head>
    <body>
        {% for tag in tags %}
            {% set pickup, order, items, units = tag.pickup, tag.order, tag["items"], tag.units %}
            {% set transfer_barcode, order_barcode = tag.transfer_barcode, tag.order_barcode %}
            <div class="tag">
                <header class="tag-header">
                    <div class="tag-kind">{% if pickup.mode == "reserve" %}Hold in store{% else %}Store pickup{% endif %}</div>
                    <dl class="tag-route">
                        <dt class="tag-dt">From</dt>
                        <dd class="tag-dd tag-dd-strong">{{ pickup.source.name if pickup.source else "-" }}</dd>
                        <dt class="tag-dt">To</dt>
                        <dd class="tag-dd tag-dd-strong">{{ pickup.store.name }}</dd>
                    </dl>
                </header>
                {% if pickup.transfer_code %}
                    <section class="tag-section">
                        {% if transfer_barcode %}<div class="tag-barcode">{{ transfer_barcode|safe }}</div>{% endif %}
                        <div class="tag-code">{{ pickup.transfer_code }}</div>
                        <dl class="tag-route">
                            <dt class="tag-dt">Transport Slip</dt>
                            <dd class="tag-dd">{{ pickup.transport_slip|default("-", True) }}</dd>
                            <dt class="tag-dt">ATCUD</dt>
                            <dd class="tag-dd">{{ pickup.atcud|default("-", True) }}</dd>
                        </dl>
                    </section>
                {% endif %}
                <section class="tag-section">
                    {% if order_barcode %}<div class="tag-barcode">{{ order_barcode|safe }}</div>{% endif %}
                    <div class="tag-code">{{ order.reference }}</div>
                </section>
                <section class="tag-section">
                    <h2 class="tag-title">Contents · {{ units }}</h2>
                    <ul class="tag-items">
                        {% for item in items %}
                            <li class="tag-item">
                                <div class="tag-item-name">{{ item.quantity }} x {{ item.description }}{% if item.size %} ({{ item.size }}){% endif %}</div>
                                {% if item.barcode %}<div class="tag-item-barcode">{{ item.barcode|safe }}</div>{% endif %}
                                <div class="tag-item-code">{{ item.code|default("-", True) }}</div>
                            </li>
                        {% endfor %}
                    </ul>
                </section>
            </div>
        {% endfor %}
    </body>
</html>
