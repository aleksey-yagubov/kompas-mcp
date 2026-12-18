# add_mate

Сопряжение двух явно выбранных объектов сборки; value — мм или градусы.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "first": {
      "type": "string"
    },
    "second": {
      "type": "string"
    },
    "kind": {
      "type": "string",
      "enum": [
        "coincident",
        "parallel",
        "perpendicular",
        "concentric",
        "distance",
        "angle"
      ]
    },
    "name": {
      "type": "string"
    },
    "value": {
      "type": "number"
    }
  },
  "required": [
    "first",
    "second",
    "kind",
    "name"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
