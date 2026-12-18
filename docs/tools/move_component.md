# move_component

Задать локальное положение компонента и необязательные углы Эйлера v,fi,fau (градусы). Временно снимает фиксацию на время перемещения/перестроения, затем задаёт fixed; без fixed сохраняет прежнюю фиксацию. При исключении восстанавливает прежнюю фиксацию. Сопряжения не отключает.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "object_id": {
      "type": "string"
    },
    "position": {
      "type": "array",
      "items": {
        "type": "number"
      },
      "minItems": 3,
      "maxItems": 3
    },
    "rotation": {
      "type": "array",
      "items": {
        "type": "number"
      },
      "minItems": 3,
      "maxItems": 3
    },
    "fixed": {
      "type": "boolean"
    }
  },
  "required": [
    "object_id",
    "position"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
