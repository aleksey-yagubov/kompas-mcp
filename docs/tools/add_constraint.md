# add_constraint

Ограничение/размер указанного sketch_id; ID элементов относятся к этому эскизу. Для связей укажите partners; point_index/partner_index — точки по справке KsAPI. Размеры в мм, углы в градусах.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "sketch_id": {
      "type": "string"
    },
    "object_id": {
      "type": "string"
    },
    "kind": {
      "type": "string",
      "enum": [
        "horizontal",
        "vertical",
        "parallel",
        "perpendicular",
        "coincident",
        "tangent",
        "equal_length",
        "equal_radius",
        "fixed",
        "length",
        "radius",
        "angle"
      ]
    },
    "partners": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "minItems": 1
    },
    "value": {
      "type": "number"
    },
    "point_index": {
      "type": "integer",
      "minimum": 0
    },
    "partner_index": {
      "type": "integer",
      "minimum": 0
    }
  },
  "required": [
    "object_id",
    "kind",
    "sketch_id"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
