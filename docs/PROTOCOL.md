# Device protocol

The desktop application and the ESP32 talk over plain HTTP on port 80. The paths and values below are the ones the application uses and the firmware implements; they are in Spanish because the original device used them, and they were kept so the application stays compatible with it.

## Read the state

```
GET /estado
```

```json
{"puerta": "cerrada", "ventana1": "abierta", "ventana2": "cerrada", "ip": "192.168.1.50"}
```

`puerta` = door, `ventana1` / `ventana2` = windows. Values are `abierta` (open) or `cerrada` (closed). A missing key or any other value is shown by the application as **unknown**, not as closed.

## Send a command

```
POST /puerta?accion=abrir
POST /puerta?accion=cerrar
POST /ventana?numero=1&accion=abrir
POST /ventana?numero=2&accion=cerrar
```

Success: HTTP 200 with the text `OK`. The reply confirms that the command was accepted, not that the mechanism reached its position; the application waits for the next `/estado` to show the new state.

## Errors

A missing or invalid parameter returns HTTP 400 and a JSON body, for example:

```json
{"error": "Missing parameter accion", "code": 400}
```

Any other path or method returns HTTP 404.

## Application behavior

- The state is requested every second by default. While the device does not answer, the application retries every 2 seconds and never gives up.
- Three consecutive failures mark the connection as lost; the first success marks it as restored.
- Every reply sent by the firmware includes `Access-Control-Allow-Origin: *`.

## Security note

The protocol has no authentication or encryption. Use it only on a trusted local network.
