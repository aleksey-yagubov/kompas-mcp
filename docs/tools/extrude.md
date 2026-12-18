# extrude

Выдавливание: new/union/cut. Все 7 end_type; по умолчанию blind требует depth. До/за поверхностью или вершиной нужен depth_object_id. direction относительно нормали эскиза, по умолчанию normal; both требует second с независимыми параметрами обратного направления; mid_plane — blind с общей depth. После Update возвращает фактические режимы.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "sketch_id": {
      "type": "string"
    },
    "name": {
      "type": "string"
    },
    "operation": {
      "type": "string",
      "enum": [
        "new",
        "union",
        "cut"
      ]
    },
    "body_ids": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "minItems": 1
    },
    "end_type": {
      "type": "string",
      "enum": [
        "blind",
        "through_all",
        "nearest_surface",
        "up_to_vertex",
        "beyond_vertex",
        "up_to_surface",
        "beyond_surface"
      ]
    },
    "depth": {
      "type": "number",
      "minimum": 0,
      "description": "мм: глубина >0 для blind; отступ >=0 до/за объектом. Для through_all/nearest_surface не задавать."
    },
    "depth_object_id": {
      "type": "string"
    },
    "direction": {
      "type": "string",
      "enum": [
        "normal",
        "reverse",
        "both",
        "mid_plane"
      ]
    },
    "second": {
      "type": "object",
      "properties": {
        "end_type": {
          "type": "string",
          "enum": [
            "blind",
            "through_all",
            "nearest_surface",
            "up_to_vertex",
            "beyond_vertex",
            "up_to_surface",
            "beyond_surface"
          ]
        },
        "depth": {
          "type": "number",
          "minimum": 0,
          "description": "мм: глубина >0 для blind; отступ >=0 до/за объектом. Для through_all/nearest_surface не задавать."
        },
        "depth_object_id": {
          "type": "string"
        }
      },
      "additionalProperties": false
    }
  },
  "required": [
    "sketch_id",
    "name"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
