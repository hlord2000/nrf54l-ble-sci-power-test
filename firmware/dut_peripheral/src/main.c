/*
 * Ultra-low-power BLE Shorter Connection Intervals (SCI) DUT Peripheral
 * - Zero UART, zero console, zero logging, zero LEDs, zero polling timers
 * - Exposes custom GATT service for min-interval readout, active GATT data
 *   writes (Write-With-Response / Write-Without-Response), and quiet sleep
 *   control (allows measuring true System ON Idle with radio off).
 */

#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/util.h>
#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/conn.h>
#include <zephyr/bluetooth/gatt.h>
#include <zephyr/bluetooth/hci.h>
#include <zephyr/bluetooth/uuid.h>

#define DEVICE_NAME	CONFIG_BT_DEVICE_NAME
#define DEVICE_NAME_LEN (sizeof(DEVICE_NAME) - 1)

/* Custom SCI Power Test GATT Service UUIDs */
#define BT_UUID_SCI_TEST_SVC_VAL                                                                   \
	BT_UUID_128_ENCODE(0x5c170001, 0x49ac, 0x4905, 0x9702, 0x6e836da4cadd)
#define BT_UUID_SCI_MIN_INT_CHAR_VAL                                                               \
	BT_UUID_128_ENCODE(0x5c170002, 0x49ac, 0x4905, 0x9702, 0x6e836da4cadd)
#define BT_UUID_SCI_DATA_CHAR_VAL                                                                  \
	BT_UUID_128_ENCODE(0x5c170003, 0x49ac, 0x4905, 0x9702, 0x6e836da4cadd)
#define BT_UUID_SCI_CTRL_CHAR_VAL                                                                  \
	BT_UUID_128_ENCODE(0x5c170004, 0x49ac, 0x4905, 0x9702, 0x6e836da4cadd)

#define BT_UUID_SCI_TEST_SVC	 BT_UUID_DECLARE_128(BT_UUID_SCI_TEST_SVC_VAL)
#define BT_UUID_SCI_MIN_INT_CHAR BT_UUID_DECLARE_128(BT_UUID_SCI_MIN_INT_CHAR_VAL)
#define BT_UUID_SCI_DATA_CHAR	 BT_UUID_DECLARE_128(BT_UUID_SCI_DATA_CHAR_VAL)
#define BT_UUID_SCI_CTRL_CHAR	 BT_UUID_DECLARE_128(BT_UUID_SCI_CTRL_CHAR_VAL)

#define CTRL_CMD_QUIET_SLEEP 0x01

static uint16_t local_min_interval_us;
static uint8_t pending_sleep_sec;
static struct bt_conn *default_conn;

static const struct bt_data ad[] = {
	BT_DATA_BYTES(BT_DATA_FLAGS, (BT_LE_AD_GENERAL | BT_LE_AD_NO_BREDR)),
	BT_DATA_BYTES(BT_DATA_UUID128_ALL, BT_UUID_SCI_TEST_SVC_VAL),
};

static const struct bt_data sd[] = {
	BT_DATA(BT_DATA_NAME_COMPLETE, DEVICE_NAME, DEVICE_NAME_LEN),
};

/* Fixed 100.0 ms advertising interval (0x00A0 * 0.625 ms = 100 ms) */
static const struct bt_le_adv_param adv_param_100ms =
	BT_LE_ADV_PARAM_INIT(BT_LE_ADV_OPT_CONN, 0x00A0, 0x00A0, NULL);

static void adv_restart_work_fn(struct k_work *work)
{
	ARG_UNUSED(work);
	if (default_conn == NULL) {
		(void)bt_le_adv_start(&adv_param_100ms, ad, ARRAY_SIZE(ad), sd, ARRAY_SIZE(sd));
	}
}

static K_WORK_DELAYABLE_DEFINE(adv_restart_work, adv_restart_work_fn);

static ssize_t read_min_interval(struct bt_conn *conn, const struct bt_gatt_attr *attr, void *buf,
				 uint16_t len, uint16_t offset)
{
	uint16_t val = sys_cpu_to_le16(local_min_interval_us);

	return bt_gatt_attr_read(conn, attr, buf, len, offset, &val, sizeof(val));
}

static ssize_t write_data(struct bt_conn *conn, const struct bt_gatt_attr *attr, const void *buf,
			  uint16_t len, uint16_t offset, uint8_t flags)
{
	ARG_UNUSED(conn);
	ARG_UNUSED(attr);
	ARG_UNUSED(buf);
	ARG_UNUSED(offset);
	ARG_UNUSED(flags);
	/* Minimal handler: immediately acknowledge ATT write */
	return len;
}

static ssize_t write_ctrl(struct bt_conn *conn, const struct bt_gatt_attr *attr, const void *buf,
			  uint16_t len, uint16_t offset, uint8_t flags)
{
	ARG_UNUSED(conn);
	ARG_UNUSED(attr);
	ARG_UNUSED(offset);
	ARG_UNUSED(flags);

	if (len >= 2) {
		const uint8_t *bytes = buf;

		if (bytes[0] == CTRL_CMD_QUIET_SLEEP) {
			pending_sleep_sec = bytes[1];
		}
	}

	return len;
}

BT_GATT_SERVICE_DEFINE(
	sci_test_svc, BT_GATT_PRIMARY_SERVICE(BT_UUID_SCI_TEST_SVC),
	BT_GATT_CHARACTERISTIC(BT_UUID_SCI_MIN_INT_CHAR, BT_GATT_CHRC_READ, BT_GATT_PERM_READ,
			       read_min_interval, NULL, NULL),
	BT_GATT_CHARACTERISTIC(BT_UUID_SCI_DATA_CHAR,
			       BT_GATT_CHRC_WRITE | BT_GATT_CHRC_WRITE_WITHOUT_RESP,
			       BT_GATT_PERM_WRITE, NULL, write_data, NULL),
	BT_GATT_CHARACTERISTIC(BT_UUID_SCI_CTRL_CHAR, BT_GATT_CHRC_WRITE, BT_GATT_PERM_WRITE, NULL,
			       write_ctrl, NULL));

static void connected(struct bt_conn *conn, uint8_t err)
{
	if (err) {
		return;
	}

	default_conn = bt_conn_ref(conn);
	(void)bt_le_adv_stop();

#if defined(CONFIG_BT_SMP)
	(void)bt_conn_set_security(conn, BT_SECURITY_L2);
#endif
}

static void disconnected(struct bt_conn *conn, uint8_t reason)
{
	ARG_UNUSED(conn);
	ARG_UNUSED(reason);

	if (default_conn) {
		bt_conn_unref(default_conn);
		default_conn = NULL;
	}

	uint8_t sleep_s = pending_sleep_sec;
	pending_sleep_sec = 0;

	if (sleep_s > 0) {
		/* Stay completely radio-quiet in System ON Idle for sleep_s seconds */
		k_work_reschedule(&adv_restart_work, K_SECONDS(sleep_s));
	} else {
		k_work_reschedule(&adv_restart_work, K_MSEC(50));
	}
}

static bool le_param_req(struct bt_conn *conn, struct bt_le_conn_param *param)
{
	ARG_UNUSED(conn);
	ARG_UNUSED(param);
	return true;
}

BT_CONN_CB_DEFINE(conn_callbacks) = {
	.connected = connected,
	.disconnected = disconnected,
	.le_param_req = le_param_req,
};

int main(void)
{
	int err;

	err = bt_enable(NULL);
	if (err) {
		return 0;
	}

	err = bt_conn_le_read_min_conn_interval(&local_min_interval_us);
	if (err) {
		local_min_interval_us = 750;
	}

	(void)bt_le_adv_start(&adv_param_100ms, ad, ARRAY_SIZE(ad), sd, ARRAY_SIZE(sd));

	/* Main thread sleeps forever so CPU stays in System ON Idle */
	for (;;) {
		k_sleep(K_FOREVER);
	}
}
