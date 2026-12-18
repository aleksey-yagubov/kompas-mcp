# set_appearance

Изменить цвет #RRGGBB, прозрачность (0..1 по API) или наследование. Явный цвет/прозрачность включают own. Без object_id — корневая деталь.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "object_id": {
      "type": "string"
    },
    "color": {
      "type": "string"
    },
    "transparency": {
      "type": "number",
      "minimum": 0,
      "maximum": 1
    },
    "color_mode": {
      "type": "string",
      "enum": [
        "own",
        "owner",
        "source",
        "layer"
      ]
    }
  },
  "required": [],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
