# PWM — Change the duty cycle

[Open the diagram](Raspberry%20Pi%20PWM%20pulse%20width.frog)

Generate a 500 Hz signal and change the duty cycle from 25% to 50%.

## Before you run

Choose Embedded and a Raspberry Pi Target with the required peripheral. The supplied ARM64 project VM models GPIO only. Use pwm-virtual-channels.json as reference data for a matching test fixture.

## Try it

For Raspberry Pi Target, map Led to a PWM channel in the target profile. The diagram sets a 2,000,000 ns period and starts at a 500,000 ns pulse width. While enabled, it requests 1,000,000 ns and reads back the settings. Expect Period read (ns) = 2,000,000, Pulse width read (ns) = 1,000,000, PWM was enabled = true and PWM error = false. The diagram then stops and releases the channel. On the physical bench, measure the signal with an instrument.

## Included files

- [pwm-virtual-channels.json](pwm-virtual-channels.json)
