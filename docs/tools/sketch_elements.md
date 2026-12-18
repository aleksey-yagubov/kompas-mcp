# sketch_elements

Получить все объекты эскиза, включая размеры, их ограничения и состояние решателя. Временно входит в редактирование.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "sketch_id": {
      "type": "string"
    }
  },
  "required": [
    "sketch_id"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
