/*
 * BLE Shorter Connection Intervals (SCI) Peer Central Controller & Telemetry Logger
 * - Runs on the peer DK (NOT connected to PPK2)
 * - Auto-scans and connects to SCI_DUT, encrypts, discovers handles, updates to
 *   LE 2M PHY and lowest frame space, then accepts simple UART line commands:
 *     status
 *     interval <us>       (e.g. interval 750, interval 1000, interval 30000)
 *     traffic on|off      (continuous 20-byte GATT Write-With-Response ping-pong)
 *     sleep <sec>         (tells DUT to sleep radio-quiet for <sec> s, then disconnects)
 *     disconnect          (disconnects & stops scanning so DUT enters 100 ms adv)
 *     connect             (restarts scanning & connects to DUT)
 */

#include <stdlib.h>
#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/console/console.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/printk.h>
#include <zephyr/sys/util.h>
#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/conn.h>
#include <zephyr/bluetooth/gatt.h>
#include <zephyr/bluetooth/hci.h>
#include <zephyr/bluetooth/uuid.h>
#include <bluetooth/scan.h>
#include <bluetooth/gatt_dm.h>

#define INTERVAL_INITIAL_1_25MS 8 /* 10 ms initial connection interval */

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
#define DATA_PAYLOAD_LEN     20

static struct bt_conn *default_conn;
static bool link_ready;
static bool auto_reconnect = true;

static uint16_t local_min_interval_us;
static uint16_t remote_min_interval_us;
static uint32_t current_interval_us;
static uint16_t current_fsu_us;
static uint8_t current_tx_phy;
static uint8_t current_rx_phy;

static uint16_t min_int_handle;
static uint16_t data_handle;
static uint16_t ctrl_handle;

static K_SEM_DEFINE(setup_sem, 0, 1);
static K_SEM_DEFINE(phy_sem, 0, 1);
static K_SEM_DEFINE(fsu_sem, 0, 1);
static K_SEM_DEFINE(min_int_sem, 0, 1);
static K_SEM_DEFINE(traffic_wake_sem, 0, 1);
static K_SEM_DEFINE(write_done_sem, 0, 1);
static K_SEM_DEFINE(ctrl_done_sem, 0, 1);

static volatile bool traffic_active;
static uint32_t tx_ok;
static uint32_t tx_err;
static uint64_t rtt_sum_us;
static uint32_t last_tx_cycles;
static uint8_t data_payload[DATA_PAYLOAD_LEN];

static struct bt_le_conn_param *init_conn_param =
	BT_LE_CONN_PARAM(INTERVAL_INITIAL_1_25MS, INTERVAL_INITIAL_1_25MS, 0, 400);

static const char *phy_str(uint8_t phy)
{
	switch (phy) {
	case BT_GAP_LE_PHY_1M:
		return "1M";
	case BT_GAP_LE_PHY_2M:
		return "2M";
	case BT_GAP_LE_PHY_CODED:
		return "Coded";
	default:
		return "?";
	}
}

static void scan_start(void)
{
	int err = bt_scan_start(BT_SCAN_TYPE_SCAN_PASSIVE);

	if (err && err != -EALREADY) {
		printk("ERR scan_start %d\n", err);
	} else {
		printk("EVT SCANNING\n");
	}
}

static void scan_filter_match(struct bt_scan_device_info *device_info,
			      struct bt_scan_filter_match *filter_match, bool connectable)
{
	ARG_UNUSED(device_info);
	ARG_UNUSED(filter_match);
	ARG_UNUSED(connectable);
}

static void scan_connecting_error(struct bt_scan_device_info *device_info)
{
	ARG_UNUSED(device_info);
	printk("ERR scan_connecting\n");
}

BT_SCAN_CB_INIT(scan_cb, scan_filter_match, NULL, scan_connecting_error, NULL);

static void scan_init(void)
{
	struct bt_le_scan_param scan_param = {
		.type = BT_LE_SCAN_TYPE_PASSIVE,
		.options = BT_LE_SCAN_OPT_FILTER_DUPLICATE,
		.interval = 0x0010,
		.window = 0x0010,
	};

	struct bt_scan_init_param scan_init = {
		.connect_if_match = true,
		.scan_param = &scan_param,
		.conn_param = init_conn_param,
	};

	bt_scan_init(&scan_init);
	bt_scan_cb_register(&scan_cb);
	(void)bt_scan_filter_add(BT_SCAN_FILTER_TYPE_UUID, BT_UUID_SCI_TEST_SVC);
	(void)bt_scan_filter_enable(BT_SCAN_UUID_FILTER, false);
}

static uint8_t read_min_int_cb(struct bt_conn *conn, uint8_t err,
			       struct bt_gatt_read_params *params, const void *data,
			       uint16_t length)
{
	ARG_UNUSED(conn);
	ARG_UNUSED(params);

	if (!err && data && length == sizeof(uint16_t)) {
		remote_min_interval_us = sys_get_le16(data);
	}
	k_sem_give(&min_int_sem);
	return BT_GATT_ITER_STOP;
}

static void dm_completed(struct bt_gatt_dm *dm, void *context)
{
	ARG_UNUSED(context);
	const struct bt_gatt_dm_attr *chrc;
	const struct bt_gatt_dm_attr *val;

	min_int_handle = 0;
	data_handle = 0;
	ctrl_handle = 0;

	chrc = bt_gatt_dm_char_by_uuid(dm, BT_UUID_SCI_MIN_INT_CHAR);
	if (chrc && (val = bt_gatt_dm_attr_next(dm, chrc)) != NULL) {
		min_int_handle = val->handle;
	}

	chrc = bt_gatt_dm_char_by_uuid(dm, BT_UUID_SCI_DATA_CHAR);
	if (chrc && (val = bt_gatt_dm_attr_next(dm, chrc)) != NULL) {
		data_handle = val->handle;
	}

	chrc = bt_gatt_dm_char_by_uuid(dm, BT_UUID_SCI_CTRL_CHAR);
	if (chrc && (val = bt_gatt_dm_attr_next(dm, chrc)) != NULL) {
		ctrl_handle = val->handle;
	}

	bt_gatt_dm_data_release(dm);
	printk("EVT DISCOVERY min=0x%04x data=0x%04x ctrl=0x%04x\n", min_int_handle, data_handle,
	       ctrl_handle);
	k_sem_give(&setup_sem);
}

static void dm_not_found(struct bt_conn *conn, void *context)
{
	ARG_UNUSED(conn);
	ARG_UNUSED(context);
	printk("ERR service_not_found\n");
}

static void dm_error(struct bt_conn *conn, int err, void *context)
{
	ARG_UNUSED(conn);
	ARG_UNUSED(context);
	printk("ERR discovery %d\n", err);
}

static struct bt_gatt_dm_cb dm_cb = {
	.completed = dm_completed,
	.service_not_found = dm_not_found,
	.error_found = dm_error,
};

static void connected(struct bt_conn *conn, uint8_t err)
{
	if (err) {
		printk("ERR connect 0x%02x %s\n", err, bt_hci_err_to_str(err));
		if (auto_reconnect) {
			scan_start();
		}
		return;
	}

	default_conn = bt_conn_ref(conn);
	(void)bt_scan_stop();

	struct bt_conn_info info;
	if (bt_conn_get_info(conn, &info) == 0) {
		current_interval_us = info.le.interval_us;
	}
	current_tx_phy = BT_GAP_LE_PHY_1M;
	current_rx_phy = BT_GAP_LE_PHY_1M;
	current_fsu_us = 150;
	link_ready = false;

	printk("EVT CONNECTED interval_us=%u\n", current_interval_us);
}

static void disconnected(struct bt_conn *conn, uint8_t reason)
{
	ARG_UNUSED(conn);
	traffic_active = false;
	link_ready = false;
	k_sem_give(&write_done_sem);

	if (default_conn) {
		bt_conn_unref(default_conn);
		default_conn = NULL;
	}

	printk("EVT DISCONNECTED reason=0x%02x %s\n", reason, bt_hci_err_to_str(reason));

	if (auto_reconnect) {
		scan_start();
	}
}

static void security_changed(struct bt_conn *conn, bt_security_t level, enum bt_security_err err)
{
	printk("EVT SECURITY level=%d err=%d\n", level, err);
	if (err == 0) {
		int derr = bt_gatt_dm_start(conn, BT_UUID_SCI_TEST_SVC, &dm_cb, NULL);
		if (derr) {
			printk("ERR dm_start %d\n", derr);
		}
	}
}

static void le_phy_updated(struct bt_conn *conn, struct bt_conn_le_phy_info *param)
{
	ARG_UNUSED(conn);
	current_tx_phy = param->tx_phy;
	current_rx_phy = param->rx_phy;
	printk("EVT PHY tx=%s rx=%s\n", phy_str(param->tx_phy), phy_str(param->rx_phy));
	k_sem_give(&phy_sem);
}

static void frame_space_updated(struct bt_conn *conn,
				const struct bt_conn_le_frame_space_updated *params)
{
	ARG_UNUSED(conn);
	if (params->status == BT_HCI_ERR_SUCCESS) {
		current_fsu_us = params->frame_space;
		printk("EVT FSU status=0 frame_space_us=%u phys=0x%02x\n", params->frame_space,
		       params->phys);
	} else {
		printk("EVT FSU status=0x%02x %s\n", params->status,
		       bt_hci_err_to_str(params->status));
	}
	k_sem_give(&fsu_sem);
}

static void conn_rate_changed(struct bt_conn *conn, uint8_t status,
			      const struct bt_conn_le_conn_rate_changed *params)
{
	ARG_UNUSED(conn);
	if (status == BT_HCI_ERR_SUCCESS) {
		current_interval_us = params->interval_us;
		printk("EVT INTERVAL status=0 interval_us=%u subrate=%u latency=%u timeout_ms=%u\n",
		       params->interval_us, params->subrate_factor, params->peripheral_latency,
		       params->supervision_timeout_10ms * 10);
	} else {
		printk("EVT INTERVAL status=0x%02x %s\n", status, bt_hci_err_to_str(status));
	}
}

BT_CONN_CB_DEFINE(conn_callbacks) = {
	.connected = connected,
	.disconnected = disconnected,
	.security_changed = security_changed,
	.le_phy_updated = le_phy_updated,
	.frame_space_updated = frame_space_updated,
	.conn_rate_changed = conn_rate_changed,
};

/* Dedicated thread to perform post-discovery link setup (2M PHY + FSU + min interval) */
static void setup_thread_fn(void *p1, void *p2, void *p3)
{
	ARG_UNUSED(p1);
	ARG_UNUSED(p2);
	ARG_UNUSED(p3);

	for (;;) {
		k_sem_take(&setup_sem, K_FOREVER);
		if (!default_conn) {
			continue;
		}

		if (min_int_handle) {
			static struct bt_gatt_read_params rp;
			rp.func = read_min_int_cb;
			rp.handle_count = 1;
			rp.single.handle = min_int_handle;
			rp.single.offset = 0;
			k_sem_reset(&min_int_sem);
			if (bt_gatt_read(default_conn, &rp) == 0) {
				k_sem_take(&min_int_sem, K_SECONDS(3));
			}
		}

		struct bt_conn_le_phy_param phy = {
			.options = BT_CONN_LE_PHY_OPT_NONE,
			.pref_rx_phy = BT_GAP_LE_PHY_2M,
			.pref_tx_phy = BT_GAP_LE_PHY_2M,
		};
		k_sem_reset(&phy_sem);
		if (bt_conn_le_phy_update(default_conn, &phy) == 0) {
			k_sem_take(&phy_sem, K_SECONDS(3));
		}

		const struct bt_conn_le_frame_space_update_param fsu = {
			.phys = BT_HCI_LE_FRAME_SPACE_UPDATE_PHY_2M_MASK,
			.spacing_types = BT_CONN_LE_FRAME_SPACE_TYPES_MASK_ACL_IFS,
			.frame_space_min = 0,
			.frame_space_max = 150,
		};
		k_sem_reset(&fsu_sem);
		if (bt_conn_le_frame_space_update(default_conn, &fsu) == 0) {
			k_sem_take(&fsu_sem, K_SECONDS(3));
		}

		link_ready = true;
		uint16_t common = MAX(local_min_interval_us, remote_min_interval_us);
		printk("EVT READY local_min=%u peer_min=%u common_min=%u phy=%s fsu_us=%u "
		       "interval_us=%u\n",
		       local_min_interval_us, remote_min_interval_us, common,
		       phy_str(current_tx_phy), current_fsu_us, current_interval_us);
	}
}

K_THREAD_DEFINE(setup_tid, 2048, setup_thread_fn, NULL, NULL, NULL, 7, 0, 0);

static void data_write_cb(struct bt_conn *conn, uint8_t err, struct bt_gatt_write_params *params)
{
	ARG_UNUSED(conn);
	ARG_UNUSED(params);

	if (err == 0) {
		uint32_t dt_cyc = k_cycle_get_32() - last_tx_cycles;
		uint32_t rtt_us = (uint32_t)(k_cyc_to_ns_floor64(dt_cyc) / 1000ULL);
		tx_ok++;
		rtt_sum_us += rtt_us;
	} else {
		tx_err++;
	}
	k_sem_give(&write_done_sem);
}

static void traffic_thread_fn(void *p1, void *p2, void *p3)
{
	ARG_UNUSED(p1);
	ARG_UNUSED(p2);
	ARG_UNUSED(p3);
	static struct bt_gatt_write_params wp;

	for (int i = 0; i < DATA_PAYLOAD_LEN; i++) {
		data_payload[i] = (uint8_t)(0xA0 + i);
	}

	for (;;) {
		k_sem_take(&traffic_wake_sem, K_FOREVER);

		while (traffic_active && default_conn && data_handle) {
			wp.func = data_write_cb;
			wp.handle = data_handle;
			wp.offset = 0;
			wp.data = data_payload;
			wp.length = DATA_PAYLOAD_LEN;

			k_sem_reset(&write_done_sem);
			last_tx_cycles = k_cycle_get_32();
			int err = bt_gatt_write(default_conn, &wp);
			if (err) {
				tx_err++;
				k_sleep(K_MSEC(5));
				continue;
			}
			/* Wait for ATT Write Response before queuing next write */
			k_sem_take(&write_done_sem, K_SECONDS(2));
		}
	}
}

K_THREAD_DEFINE(traffic_tid, 2048, traffic_thread_fn, NULL, NULL, NULL, 6, 0, 0);

static void ctrl_write_cb(struct bt_conn *conn, uint8_t err, struct bt_gatt_write_params *params)
{
	ARG_UNUSED(conn);
	ARG_UNUSED(err);
	ARG_UNUSED(params);
	k_sem_give(&ctrl_done_sem);
}

static void handle_cmd(char *line)
{
	if (strcmp(line, "status") == 0) {
		uint32_t avg_rtt = tx_ok ? (uint32_t)(rtt_sum_us / tx_ok) : 0;
		printk("STATUS connected=%d ready=%d interval_us=%u phy=%s fsu_us=%u traffic=%d "
		       "tx_ok=%u tx_err=%u avg_rtt_us=%u\n",
		       default_conn ? 1 : 0, link_ready ? 1 : 0, current_interval_us,
		       phy_str(current_tx_phy), current_fsu_us, traffic_active ? 1 : 0, tx_ok,
		       tx_err, avg_rtt);
	} else if (strncmp(line, "interval ", 9) == 0) {
		uint32_t req_us = (uint32_t)strtoul(line + 9, NULL, 10);
		if (!default_conn || !link_ready) {
			printk("ERR not_ready\n");
			return;
		}
		if (req_us < 375 || (req_us % 125) != 0) {
			printk("ERR invalid_interval %u\n", req_us);
			return;
		}
		const struct bt_conn_le_conn_rate_param params = {
			.interval_min_125us = (uint16_t)(req_us / 125),
			.interval_max_125us = (uint16_t)(req_us / 125),
			.subrate_min = 1,
			.subrate_max = 1,
			.max_latency = 0,
			.continuation_number = 0,
			.supervision_timeout_10ms = 400,
			.min_ce_len_125us = BT_HCI_LE_SCI_CE_LEN_MIN_125US,
			.max_ce_len_125us = BT_HCI_LE_SCI_CE_LEN_MAX_125US,
		};
		int err = bt_conn_le_conn_rate_request(default_conn, &params);
		if (err) {
			printk("ERR conn_rate_request %d\n", err);
		} else {
			printk("OK interval_req %u\n", req_us);
		}
	} else if (strcmp(line, "traffic on") == 0) {
		if (!default_conn || !link_ready || !data_handle) {
			printk("ERR not_ready\n");
			return;
		}
		tx_ok = 0;
		tx_err = 0;
		rtt_sum_us = 0;
		traffic_active = true;
		k_sem_give(&traffic_wake_sem);
		printk("EVT TRAFFIC on\n");
	} else if (strcmp(line, "traffic off") == 0) {
		traffic_active = false;
		k_sleep(K_MSEC(50));
		uint32_t avg_rtt = tx_ok ? (uint32_t)(rtt_sum_us / tx_ok) : 0;
		printk("EVT TRAFFIC off tx_ok=%u tx_err=%u avg_rtt_us=%u\n", tx_ok, tx_err, avg_rtt);
	} else if (strncmp(line, "sleep ", 6) == 0) {
		uint8_t sec = (uint8_t)strtoul(line + 6, NULL, 10);
		if (!default_conn || !ctrl_handle) {
			printk("ERR not_connected\n");
			return;
		}
		traffic_active = false;
		k_sleep(K_MSEC(30));
		static uint8_t cmd_buf[2];
		static struct bt_gatt_write_params wp;
		cmd_buf[0] = CTRL_CMD_QUIET_SLEEP;
		cmd_buf[1] = sec;
		wp.func = ctrl_write_cb;
		wp.handle = ctrl_handle;
		wp.offset = 0;
		wp.data = cmd_buf;
		wp.length = sizeof(cmd_buf);
		k_sem_reset(&ctrl_done_sem);
		int err = bt_gatt_write(default_conn, &wp);
		if (err == 0) {
			k_sem_take(&ctrl_done_sem, K_SECONDS(2));
		}
		auto_reconnect = false;
		(void)bt_conn_disconnect(default_conn, BT_HCI_ERR_REMOTE_USER_TERM_CONN);
		printk("EVT SLEEP %u\n", sec);
	} else if (strcmp(line, "disconnect") == 0) {
		traffic_active = false;
		auto_reconnect = false;
		if (default_conn) {
			(void)bt_conn_disconnect(default_conn, BT_HCI_ERR_REMOTE_USER_TERM_CONN);
		} else {
			(void)bt_scan_stop();
			printk("EVT DISCONNECTED reason=0x00 already\n");
		}
	} else if (strcmp(line, "connect") == 0) {
		auto_reconnect = true;
		if (!default_conn) {
			scan_start();
		} else {
			printk("OK already_connected\n");
		}
	} else if (line[0] != '\0') {
		printk("ERR unknown_cmd %s\n", line);
	}
}

int main(void)
{
	int err;

	console_getline_init();
	printk("EVT BOOT sci_peer_central\n");

	err = bt_enable(NULL);
	if (err) {
		printk("ERR bt_enable %d\n", err);
		return 0;
	}

	err = bt_conn_le_read_min_conn_interval(&local_min_interval_us);
	if (err) {
		printk("ERR read_min_conn_interval %d\n", err);
		local_min_interval_us = 750;
	}
	printk("EVT LOCAL_MIN interval_us=%u\n", local_min_interval_us);

	const struct bt_conn_le_conn_rate_param defaults = {
		.interval_min_125us = local_min_interval_us / 125,
		.interval_max_125us = 100000 / 125,
		.subrate_min = 1,
		.subrate_max = 1,
		.max_latency = 5,
		.continuation_number = 0,
		.supervision_timeout_10ms = 400,
		.min_ce_len_125us = BT_HCI_LE_SCI_CE_LEN_MIN_125US,
		.max_ce_len_125us = BT_HCI_LE_SCI_CE_LEN_MAX_125US,
	};
	err = bt_conn_le_conn_rate_set_defaults(&defaults);
	if (err) {
		printk("ERR set_defaults %d\n", err);
	}

	scan_init();
	scan_start();

	for (;;) {
		char *line = console_getline();
		if (line) {
			handle_cmd(line);
		}
	}
}
