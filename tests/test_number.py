"""Tests for the number platform."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.core import HomeAssistant
from msmart.device import AirConditioner as AC

from custom_components.midea_ac.climate import MideaClimateACDevice
from custom_components.midea_ac.device_proxy import MideaDeviceProxy
from custom_components.midea_ac.number import (MideaFanSpeedNumber,
                                               MideaPowerOffTimerNumber,
                                               MideaPowerOnTimerNumber)


@pytest.mark.parametrize("value", [1.0, 22.0, 23.0, 99.0, 100.0])
async def test_custom_fan_speed_float(
    hass: HomeAssistant,
    value: float,
) -> None:
    """Number writes must leave climate fan mode readable before a refresh."""
    device = MideaDeviceProxy(AC("0.0.0.0", 0, 0))
    coordinator = MagicMock()
    coordinator.device = device
    coordinator.apply = AsyncMock()
    number = MideaFanSpeedNumber(coordinator)
    climate = MideaClimateACDevice(hass, coordinator, {})

    await number.async_set_native_value(value)

    assert isinstance(device.fan_speed, int)
    assert device.fan_speed == value
    assert number.native_value == value
    expected_mode = (
        device.fan_speed.name.lower()
        if isinstance(device.fan_speed, AC.FanSpeed) else "custom"
    )
    assert climate.fan_mode == expected_mode
    coordinator.apply.assert_awaited_once_with()


@pytest.mark.parametrize("speed,expected", [
    (AC.FanSpeed.AUTO, None),
    (102, None),
    (AC.FanSpeed.MAX, 100),
    (100, 100),
    (AC.FanSpeed.LOW, 40),
    (30, 30),
])
def test_fan_speed_percentage_excludes_auto(speed, expected) -> None:
    """Auto is a sentinel; manual 100 percent is a distinct valid speed."""
    coordinator = MagicMock()
    coordinator.device.fan_speed = speed
    coordinator.device.FanSpeed = AC.FanSpeed
    number = MideaFanSpeedNumber(coordinator)

    assert number.native_value == expected


async def test_manual_speed_can_be_selected_from_auto() -> None:
    """An unknown number value in Auto must not prevent a manual write."""
    device = MideaDeviceProxy(AC("0.0.0.0", 0, 0))
    coordinator = MagicMock()
    coordinator.device = device
    coordinator.apply = AsyncMock()
    number = MideaFanSpeedNumber(coordinator)
    device.fan_speed = AC.FanSpeed.AUTO

    assert number.native_value is None
    await number.async_set_native_value(100.0)

    assert number.native_value == 100
    assert device.fan_speed != AC.FanSpeed.AUTO
    coordinator.apply.assert_awaited_once_with()


@pytest.mark.parametrize("entity,attr", [
    (MideaPowerOnTimerNumber, "on_timer"),
    (MideaPowerOffTimerNumber, "off_timer"),
])
async def test_timer_set_value(entity, attr) -> None:
    """Timers are sent to the device as whole minutes."""
    coordinator = MagicMock()
    coordinator.apply = AsyncMock()
    number = entity(coordinator)

    await number.async_set_native_value(45.0)

    value = getattr(coordinator.device, attr)
    assert value == 45
    assert isinstance(value, int)
    assert number.native_value == 45
    coordinator.apply.assert_awaited_once_with()


@pytest.mark.parametrize("power", [True, False])
def test_timer_availability(power) -> None:
    """The power-on timer must be usable while the unit is off."""
    coordinator = MagicMock()
    coordinator.device.online = True
    coordinator.device.power_state = power

    assert MideaPowerOnTimerNumber(coordinator).available
    assert MideaPowerOffTimerNumber(coordinator).available == power
