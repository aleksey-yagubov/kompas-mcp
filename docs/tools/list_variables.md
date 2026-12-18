# list_variables

Переменные детали, операции или вставки компонента: значения, формулы, признаки external/information, доступность и ссылки на другие документы. Без object_id — корневая деталь/сборка. Имена берите из ответа, не угадывайте.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "object_id": {
      "type": "string"
    },
    "external_only": {
      "type": "boolean"
    },
    "offset": {
      "type": "integer",
      "minimum": 0
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 500
    }
  },
  "required": [],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
