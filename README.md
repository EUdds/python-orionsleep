# python-orionsleep

Async Python client for the [Orion Sleep REST API](https://docs.orionsleep.com/api).

## Installation

```bash
pip install orionsleep
```

## Quickstart

Generate a personal API key (`os_...`) at `https://app.orionsleep.com/api-keys`.

```python
import asyncio
import os
import aiohttp
from orionsleep import ApiKeyAuth, OrionSleepClient, ZoneId


async def main() -> None:
    async with aiohttp.ClientSession() as session:
        client = OrionSleepClient(ApiKeyAuth(session, os.environ["ORION_API_KEY"]))
        account = await client.async_list_devices()

        for device in account.devices:
            state = await client.async_get_device_state(device.id)
            print(device.name, state.zones)

        if account.devices:
            await client.async_set_zone(account.devices[0].id, ZoneId.ZONE_A, temp=20.0, on=True)


asyncio.run(main())
```

## Custom / OAuth 2 Auth

Subclass `AbstractAuth` and implement `async_get_access_token()`:

```python
from orionsleep import AbstractAuth


class MyOAuthAuth(AbstractAuth):
    async def async_get_access_token(self) -> str:
        return await fetch_valid_access_token()
```

All temperatures are in degrees Celsius. See the [Orion Sleep API docs](https://docs.orionsleep.com/api) for endpoint details and error codes.

## Development

```bash
uv venv
uv pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/ruff check src tests
.venv/bin/mypy src tests
```

## License

MIT
