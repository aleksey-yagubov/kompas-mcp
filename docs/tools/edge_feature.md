# edge_feature

Фаска равных катетов или скругление на явно выбранных рёбрах. size в мм.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "kind": {
      "type": "string",
      "enum": [
        "chamfer",
        "fillet"
      ]
    },
    "edges": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "minItems": 1
    },
    "size": {
      "type": "number",
      "exclusiveMinimum": 0
    },
    "name": {
      "type": "string"
    }
  },
  "required": [
    "kind",
    "edges",
    "size",
    "name"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
