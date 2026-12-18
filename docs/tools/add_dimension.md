# add_dimension

Управляющий размер эскиза с новой именованной variable. length — длина отрезка; radius — радиус окружности/дуги; angle — угол против часовой стрелки от partner_id к object_id (отрезки с общим началом, 0<угол<180°). expression связывает с переменными детали; либо value, либо текущий размер. мм/градусы. Проверяет размер самой геометрии.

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
        "length",
        "radius",
        "angle"
      ]
    },
    "variable": {
      "type": "string"
    },
    "expression": {
      "type": "string"
    },
    "value": {
      "type": "number",
      "exclusiveMinimum": 0
    },
    "partner_id": {
      "type": "string"
    },
    "offset": {
      "type": "number",
      "exclusiveMinimum": 0
    }
  },
  "required": [
    "sketch_id",
    "object_id",
    "kind",
    "variable"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
