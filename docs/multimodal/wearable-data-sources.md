# Wearable data sources on Android and Apple platforms

Integrators often expect a phone health store to hand over raw ECG, PPG and
accelerometer streams. Mostly it does not. Health Connect on Android and
HealthKit on Apple platforms store samples that a device or app has already
derived: heart rate, heart rate variability, sleep stages, SpO2. Raw motion
comes from the operating system's sensor APIs instead, and raw PPG is not
available from either health store.

This page lists what each platform offers, through which API and permission,
and whether the data is raw or derived. OpenMed has no Health Connect or
HealthKit adapter; your app reads the platform API and passes the samples to
OpenMed. Sources in these tables were checked on 2026-12-16. Platform APIs
change, so recheck the linked page before you rely on a row.

## Android: Health Connect and SensorManager

| Data | API | Permission | Raw or derived |
| --- | --- | --- | --- |
| Heart rate series | [`HeartRateRecord`](https://developer.android.com/reference/kotlin/androidx/health/connect/client/records/HeartRateRecord), samples of beats per minute with a time | `android.permission.health.READ_HEART_RATE` | Derived |
| Resting heart rate | [`RestingHeartRateRecord`](https://developer.android.com/reference/kotlin/androidx/health/connect/client/records/RestingHeartRateRecord) | `android.permission.health.READ_RESTING_HEART_RATE` | Derived |
| Heart rate variability (RMSSD, milliseconds) | [`HeartRateVariabilityRmssdRecord`](https://developer.android.com/reference/kotlin/androidx/health/connect/client/records/HeartRateVariabilityRmssdRecord) | `android.permission.health.READ_HEART_RATE_VARIABILITY` | Derived |
| Sleep session with stages | [`SleepSessionRecord`](https://developer.android.com/reference/kotlin/androidx/health/connect/client/records/SleepSessionRecord), stages in `SleepSessionRecord.Stage` | `android.permission.health.READ_SLEEP` | Derived |
| Steps cadence | [`StepsCadenceRecord`](https://developer.android.com/reference/kotlin/androidx/health/connect/client/records/StepsCadenceRecord) | `android.permission.health.READ_STEPS` | Derived |
| Oxygen saturation (SpO2) | [`OxygenSaturationRecord`](https://developer.android.com/reference/kotlin/androidx/health/connect/client/records/OxygenSaturationRecord) | `android.permission.health.READ_OXYGEN_SATURATION` | Derived |
| Accelerometer | [`SensorManager`](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview) with `Sensor.TYPE_ACCELEROMETER`, m/s² on three axes including gravity | None up to 200 Hz; `android.permission.HIGH_SAMPLING_RATE_SENSORS` above that when the app targets Android 12 (API level 31) or higher | Raw |

The record types and permissions come from the Health Connect
[data types page](https://developer.android.com/health-and-fitness/guides/health-connect/plan/data-types)
and the [`HealthPermissions`](https://developer.android.com/reference/android/health/connect/HealthPermissions)
reference.

**Not available on Android:** Health Connect has no record type for ECG
waveforms, raw PPG or accelerometer samples. Raw motion is only available from
`SensorManager`, and only while your app is collecting it: the
[motion sensors page](https://developer.android.com/develop/sensors-and-location/sensors/sensors_motion)
describes the rate limits, and apps in the background receive no
continuous sensor events on Android 9 (API level 28) and higher. Device vendor
SDKs are out of scope for this page.

## Apple platforms: HealthKit and Core Motion

| Data | API | Permission or entitlement | Raw or derived |
| --- | --- | --- | --- |
| ECG voltages recorded by Apple Watch | [`HKElectrocardiogram`](https://developer.apple.com/documentation/healthkit/hkelectrocardiogram), voltages through [`HKElectrocardiogramQuery`](https://developer.apple.com/documentation/healthkit/hkelectrocardiogramquery) | HealthKit read authorization; read-only, apps cannot save ECG samples | Raw (voltages at the sample's `samplingFrequency`) |
| Heartbeat series | [`HKHeartbeatSeriesSample`](https://developer.apple.com/documentation/healthkit/hkheartbeatseriessample), beats through [`HKHeartbeatSeriesQuery`](https://developer.apple.com/documentation/healthkit/hkheartbeatseriesquery) | HealthKit read authorization | Derived (beat timing, not the optical signal) |
| Heart rate | [`HKQuantityTypeIdentifier.heartRate`](https://developer.apple.com/documentation/healthkit/hkquantitytypeidentifier/heartrate) | HealthKit read authorization | Derived |
| Heart rate variability (SDNN, milliseconds) | [`HKQuantityTypeIdentifier.heartRateVariabilitySDNN`](https://developer.apple.com/documentation/healthkit/hkquantitytypeidentifier/heartratevariabilitysdnn) | HealthKit read authorization | Derived |
| Sleep analysis | [`HKCategoryTypeIdentifier.sleepAnalysis`](https://developer.apple.com/documentation/healthkit/hkcategorytypeidentifier/sleepanalysis), stages in [`HKCategoryValueSleepAnalysis`](https://developer.apple.com/documentation/healthkit/hkcategoryvaluesleepanalysis) | HealthKit read authorization | Derived |
| Oxygen saturation (SpO2) | [`HKQuantityTypeIdentifier.oxygenSaturation`](https://developer.apple.com/documentation/healthkit/hkquantitytypeidentifier/oxygensaturation) | HealthKit read authorization | Derived |
| Accelerometer | [`CMMotionManager`](https://developer.apple.com/documentation/coremotion/cmmotionmanager) while the app runs, or [`CMSensorRecorder`](https://developer.apple.com/documentation/coremotion/cmsensorrecorder) for recorded history | [`NSMotionUsageDescription`](https://developer.apple.com/documentation/bundleresources/information-property-list/nsmotionusagedescription) | Raw |

HealthKit read authorization means the
[HealthKit entitlement](https://developer.apple.com/documentation/healthkit/setting-up-healthkit),
an `NSHealthShareUsageDescription` string and a call to
[`requestAuthorization(toShare:read:)`](https://developer.apple.com/documentation/healthkit/authorizing-access-to-health-data)
listing each type. HealthKit does not tell your app whether the user denied
read access to a type: a denied type returns only the samples your app saved
itself, so it can look like a type with no data.

**Not available on Apple platforms:** HealthKit has no sample type for raw PPG
or accelerometer samples. Heartbeat series, heart rate and HRV are derived
values, not the sensor signal they came from. ECG voltages are the only raw
waveform, and only for recordings that Apple Watch saved; the documented lead
is `appleWatchSimilarToLeadI`. Raw motion comes from Core Motion, not
HealthKit.

## Dates are identifiers

Every sample from either store carries wall-clock times: Health Connect records
have a `time` or `startTime` and `endTime` instant, and HealthKit samples have a
start and end date. Dates directly related to a person are identifiers (they are
one of the HIPAA Safe Harbor identifier classes; see
[HIPAA Safe Harbor Attestation](../compliance/hipaa-safe-harbor-attestation.md)).

OpenMed's waveform contracts take time as seconds relative to the start of the
recording, not as dates:

- [Non-ECG Waveform Acquisition](physiological-waveforms.md) takes
  `offsets_seconds`, nonnegative and increasing by one sampling period.
- The [ECG waveform contract](ecg-waveform-contract.md) computes
  `start_offset_seconds + index / sample_rate_hz` and rejects offsets beyond
  86,400 seconds, so epoch timestamps fail validation instead of passing through.
- The [EDF reader](edf-reader.md) never returns the header start date or time;
  its offsets are seconds from that withheld start.

Convert platform timestamps to offsets from the first sample in your app before
you build these inputs, and keep the absolute start out of OpenMed reports. If
the dates themselves must survive, for example to line up a recording with a
clinical note, use [patient-keyed date shifting](../anonymization.md) on the
note and record only the shifted start.

## Related pages

- [Android integration](../android-integration.md) and
  [OpenMedKit for Swift](../swift-openmedkit.md) for running OpenMed on device.
- [Cross-modal clock alignment](cross-modal-clock-alignment.md) for putting
  waveform evidence and other evidence on a shared clock.
