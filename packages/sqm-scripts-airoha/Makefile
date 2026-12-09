include $(TOPDIR)/rules.mk

PKG_NAME:=sqm-scripts-airoha
PKG_VERSION:=1.0.0
PKG_RELEASE:=1
PKG_LICENSE:=MIT

include $(INCLUDE_DIR)/package.mk

define Package/sqm-scripts-airoha
  SECTION:=net
  CATEGORY:=Network
  SUBMENU:=Traffic Shaping
  TITLE:=SQM piece_of_cake_xps queue script for Airoha AN7581
  DEPENDS:=@TARGET_airoha +sqm-scripts +ethtool
  PKGARCH:=all
endef

define Package/sqm-scripts-airoha/description
  Adds the "piece_of_cake_xps.qos" SQM script: piece_of_cake plus the Airoha
  AN7581 fixes (GRO fraglist off on the PPPoE path, one IFB TX queue per CPU
  through XPS). Select it in LuCI under Network -> SQM QoS -> Queue Discipline
  -> Queue setup script.

  Also turns hardware flow offloading off once at first boot, because flows
  bound in the PPE bypass every qdisc and are therefore not shaped by SQM.
endef

define Build/Prepare
endef

define Build/Configure
endef

define Build/Compile
endef

define Package/sqm-scripts-airoha/install
	$(INSTALL_DIR) $(1)/usr/lib/sqm
	$(INSTALL_BIN) ./files/piece_of_cake_xps.qos $(1)/usr/lib/sqm/
	$(INSTALL_DATA) ./files/piece_of_cake_xps.qos.help $(1)/usr/lib/sqm/
	$(INSTALL_DIR) $(1)/etc/uci-defaults
	$(INSTALL_BIN) ./files/95-sqm-airoha-hw-offload $(1)/etc/uci-defaults/
endef

$(eval $(call BuildPackage,sqm-scripts-airoha))
