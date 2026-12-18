# search_docs

Поиск по локальной официальной справке KsAPI, Python-сигнатурам и инструментам.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string"
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 30
    }
  },
  "required": [
    "query"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
