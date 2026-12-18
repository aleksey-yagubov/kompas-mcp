# execute_python

Произвольный Python в постоянном контексте процесса. Доступны ksapi,C,C3,app,doc,doc3d,part,model,ctx,emit_png. Не песочница; геометрия автоматически не проверяется.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "code": {
      "type": "string",
      "maxLength": 200000
    }
  },
  "required": [
    "code"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
