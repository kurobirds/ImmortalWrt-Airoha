# 待办

2026-09-24 整理，列的都是还没做完的。来源：pbs05 兼容性对比、1.0.1 代码审查（整理提交前的 `dffdead4ad`..`4f250b18e0`）、HG5382A 的讨论。提交号与文件路径指 [Loong1996/immortalwrt](https://github.com/Loong1996/immortalwrt) 的 `main-airoha-1.0.1` 分支；`uboot-airoha/` 即 `package/boot/uboot-airoha/`。

## 〇、`ubi part` 擦掉原厂裸分区：已改，待真机

- [ ] 补丁 205（immortalwrt `dffdead4ad`）：挂 UBI 时两个头都认不出、又不是全 FF 的块超过 2 块，且卷表里没有 `fip` 卷，就拒绝挂载、什么都不擦。原来 U-Boot 当场把这些块擦掉，我们的 `ubi` 分区从 `0x20000` 起，原厂机器第一次 `ubi part`（开机读环境时就会发生）就丢了 ZN504 的 `reservearea`、Nokia 原厂引导器的后半截，早于用户能备份。证据是那份装过 0.3.0 的 ZN504 整片备份：原厂 UBI 以外 1151 块全是被 UBI 擦过的样子
  - 真机：一台还是原厂系统的 ZN504 或 Nokia，串口载入后应看到 `PEBs hold data that UBI did not write`，恢复页按没有 UBI 处理；整片备份里原厂裸分区还在；「重建 UBI」照常
  - tcboot-to-ubi-uboot.bin（UBI 带 fip 卷、后面留着原厂数据）第一次开机仍应照旧擦掉残留、能直接「日常刷机」
- [ ] `docs/uboot-http-recovery.md` 里「ZN504 的原厂系统本身就是整片 UBI」与那份备份对不上，真机确认后改

## 一、HG5382A 并口 NAND：原厂备份与刷回原厂

并口 NAND 的 ECC 由 SoC 控制器按软件设定计算，原厂与我们的设定不同：只读写数据的整片备份在原厂闪存上读出来几乎全是 `0xff`，刷回原厂写进去的原厂读不了。SPI NAND 是芯片自带 ECC，不受影响。

已写好、没上真机（`dffdead4ad`）：

- 整片备份连 OOB 原样读出：`/dump?oob=1`，每页 2176 字节，整片 272 MiB，按芯片上的字节顺序
- 原样写回：`/stock?fmt=oob`
- 原厂闪存格式：首次迁移、UBI 挂不上时在 `/info` 里自动识别；可手动填参数、试读、保存；可用 dd 备份核对。接口 `/sfmt`，存在环境变量 `web_uboot_stock_nand`（`ecc=8,spare=28,inv=0,fdm=8,fecc=1,swap=0,src=dd,n=48`，`swap=-` 表示未确认）
- 按原厂格式写回 dd 备份：`/stock?fmt=dd&p=ecc,spare,inv,fdm,fecc,swap`
- 重建 UBI 后自动保存：当场建 env 卷，把 `_firstboot` 恢复为默认值再 `saveenv`

### 真机验证

要一台还是原厂系统的 HG5382A，串口接好。用 CI 编出的 HG5382A 的 `preloader.bin` 与 `bl31-uboot.fip`，按教程第二章经 BootROM 串口载入内存，闪存不动。

- [ ] 串口开机日志里 `EN7581 parallel NAND registered: ECC4/512, spare 28/sector`；打开页面后有 `sample page(s) for the stock flash format` 和 `format(s) tried in … ms, … decode every sample`
- [ ] 「备份下载 → 原厂格式」显示已识别，记下参数；再用原厂系统 dd 的整片备份点「核对」，应一致
- [ ] 「原始区段」整片下载，文件 285212672 字节（272 MiB），`/dumpinfo` 没有读取失败的块。若串口出现 `EN7581 read DMA incomplete`，说明自定义扇区整页 DMA 在并口上不成立，要改回按格式化扇区读、页尾 16 字节另用 PIO 读
- [ ] 把这份带 OOB 的整片备份用「刷回原厂」写回，拔电重启能进原厂系统
- [ ] 再迁移一次，改用原厂 dd 备份按原厂格式写回，能进原厂系统
- [ ] 首次迁移勾「重建 UBI」写完后，串口有 `stock flash format saved`；重启后首次初始化照常（`factory` 卷建出来），`fw_printenv web_uboot_stock_nand` 有值

### 验证之后

- [ ] 原厂格式写进 HG5382A 的板级默认值，以后的用户只需核对。C 侧还不支持：要在 `uboot-airoha/files/web-uboot/boards/an7581_fiberhome_hg5382a` 加一项（如 `stock_nand=ecc=8,...,src=board`），`assemble.py` 把它写进默认环境；页面已认 `src=board`（显示「本机型的已知格式」「内置于本 U-Boot」）
- [ ] 教程 `guide/recovery-guide.html` 机型表 HG5382A 那一行：不再写「原厂备份请在原厂系统里做」，改为在网页里带 OOB 整片下载；刷回原厂章节补两种镜像格式
- [ ] `docs/backup-and-restore.md` 同步

### 坏块标记位置（先定方向）

- [ ] 现状：BL2（ATF 补丁 100）、U-Boot（`airoha_en7581_nand.c` 的 `airoha_nfc_block_bad()`）、Linux（补丁 903）都读原始 OOB 第 0 字节，也就是物理列 512（sector 0 的 FDM0）；W29N02KV 的出厂坏块标记在列 2048，落在 sector 3 的数据区。三级一致，但出厂坏块会被当成好块，首次重建 UBI 时擦掉就永久丢了。`airoha_nfc_block_bad()` 上面那句「在物理标记位置读」的注释与实际不符
- 可选方向：
  - A：三级都做 BBM swap（数据里第 1964 字节与 FDM0 对调，MediaTek 驱动的做法）。页面布局变了，已装机器的 UBI 要重建
  - B：布局不动，首次迁移、重建 UBI 前先原样读一遍每块第一页的列 2048，出厂坏的块在我们的 FDM0 位置写上坏块标记
  - C：维持现状，只改注释并在教程里说明
- 带 OOB 的原样写回会把原厂备份里列 2048 的出厂标记一起写回去，这一点不受影响

## 二、HG5382A：改为 ECC4，与 pbs05 一致（待真机）

W29N02KVSIAF 的 BL2（ATF 补丁 100）、U-Boot（补丁 123）、Linux（补丁 904）都从 ECC8 改为 ECC4、spare 28，与 pbs05 的 BL2 和 U-Boot 相同（数据取反、FDM 8 字节纳入 ECC 本来就一致）。pbs05 自己的内核缺这颗的完整 ID，按 spare 16 读，所以他那边内核读不了他 U-Boot 写的页；我们的 904 保留完整 ID。原厂是 ECC8，照旧要重建 UBI。

- [ ] 上真机：串口载入新 preloader 与 fip，BootROM 能起 ECC4 写的 BL2（pbs05 的板子上一直是 ECC4，推断没问题）；日志 `ECC4/512, spare 28/sector`
  - 2026-09-26 热重启已过：那台混合状态的 HG5382A 串口载入的是合并前的 `ce4e3defa2`（本地备份分支 `backup/main-airoha-1.0.1-before-machine-fold`）。同样的改动现在在 `dffdead4ad`（网页 U-Boot）和 `8fb7aa6ee9`（HG5382A），写 BL2 + FIP、重建 UBI、写固件，`resetting` 后 BootROM 起了 ECC4 写的 BL2，BL2 从 UBI 读到 fip（`FIP source: UBI volume`），一路进了系统。还差一次断电冷启动
- [ ] 一块 pbs05 写过的 SIAF 板：不重建 UBI 能挂上，`factory` 卷原地可读
- [ ] 装过本项目 ECC8 版本的机器只能走串口换引导再重建 UBI（旧 U-Boot 按 ECC8 写 fip，新 BL2 读不出），Release 说明与教程已写；看要不要在网页上拦
- [ ] 挂 UBI 前抽样（immortalwrt `dffdead4ad`，补丁 205 与并口驱动）：ECC8 写过的机器（原厂或本项目旧版）串口载入 ECC4 的 U-Boot，开机读环境、`_firstboot`、恢复页 `/info` 应各只有十几行 `Uncorrectable ECC error at page … (n of 4 sectors)` 加一行 `… sampled PEBs do not decode with this ECC layout; … refusing to attach, nothing erased`，一秒左右结束，不再刷屏几分钟；识别原厂格式时不再打 ECC 错误。「重建 UBI」后照常挂载
- [ ] 别的 ECC 格式写的块不再被擦（immortalwrt `dffdead4ad`，补丁 205、恢复页）：两个头都是 ECC 错误的块数到全部块的 5%（HG5382A 为 102 块）就停扫、拒绝挂载，不管有没有 fip，什么都不擦；恢复页横幅给出备份、重建 UBI、强制挂载（`/ubiforce`，即 `ubi_force=1`）。那台 ECC8/混合状态的 HG5382A 串口载入这版：每次挂载一两秒内以 `refusing to attach` 结束、不再有 `ubi_eba_copy_leb`；强制挂载能挂上就照常；正常 ECC4 机器与 SPI NAND 机器开机不变。原厂格式识别在 ECC8 时期写过的闪存上应报 `former ECC8 format, not stock`
  - 复审修正（并进 `dffdead4ad`）：整片 ECC8（抽样就拒）的机器横幅不给强制挂载、只给备份与重建；混合状态强制挂载成功后弹框要求先重启，重启后开机能读到闪存里的环境变量；`setenv ubi_force 1; ubi part ubi` 之后 `printenv ubi_force` 应为空（用一次即删）；同一片闪存第二次挂载串口应有 `the 8 PEBs checked from the last refusal still fail ECC`、不再扫到 5%；「诊断」体检 UBI 一项说「没有挂载 … 为保护数据一块都没擦」
- [ ] 挂载、读取 UBI 不再写闪存（immortalwrt `dffdead4ad`，补丁 208、209、并口驱动、env）：U-Boot 的 UBI 不再当场擦块、搬块，留到第一次写入（写卷、saveenv）时做；ECC 读错每次只打一行、挂载扫描时汇总一行；驱动的 ECC 错误每秒最多一行；`_firstboot` 遇到读得到卷、读不出内容的环境卷不覆盖，进恢复页。HG5382A 混合状态已验证：串口载入挂载只剩三行（`169 PEBs failed ECC in their headers`），没有 `ubi_eba_copy_leb` 与擦块；写入与从闪存启动照常
  - 还差：SPI NAND 板子开机、saveenv、日常刷机照常；强制挂载后第一次写入（如保存设置）确实擦掉那批块；环境卷读不出时串口有 `The environment volumes are there but do not read back`
- [ ] 串口载入的 U-Boot 不自动启动闪存系统、不存环境（`dffdead4ad`，补丁 211、`ramboot.c`、`web_uboot_envver` 12）：BL2 经 XMODEM 收的 FIP 在 `0x81800000`，带 BL33 即判为串口载入，判完清掉 FIP 头。HG5382A 已验证：XMODEM 载入打 `Loaded over the serial port`、`Environment not saved`，倒数后直接进恢复页；写入后热重启从闪存启动没被误认、照常起系统
  - 还差：SPI NAND 板子（BL2 会往同一窗口预读 preloader 自己的 FIP，不含 BL33）正常开机不被误认、XMODEM 载入能认出；断电冷启动；恢复页「启动系统」在串口载入时能起闪存里的系统
  - 复审修正（并进 `dffdead4ad`）：恢复页用 Ctrl-C 退出后，脚本原来会接着往下走——`_firstboot` 走到 `_init_env`，原厂闪存上建卷失败就 `run ubi_format` 擦掉整个 UBI 分区（原来就有）；串口载入时接着 `run boot_ubi` 起闪存系统。改为 `_firstboot` 用 if / elif / else（串口载入、挂不上 UBI、没有 fip、环境卷读不出各进恢复页，退出即结束），串口载入的判断挪到 `boot_ubi`，恢复页「启动系统」改跑 `boot_production`，`web_uboot_envver` 12。sandbox 里七种情形跑过；HG5382A 串口载入这版认得出、刷新环境不保存（那次按着复位键，没走到 `boot_ubi`）
  - 还差真机：串口载入、不碰复位键，倒数后应先 `off` 再 `not booting the system on flash` 进恢复页；Ctrl-C 一次先试 TFTP（菜单默认项是 boot_default），再 Ctrl-C 回到命令行，全程不起闪存系统；串口载入时点「启动系统」能起；原厂闪存上首次开机在各恢复页按 Ctrl-C 都回到命令行、不擦 UBI

## 三、pbs05 兼容性遗留

- [ ] ZN515XG-D：README 把它列在支持机型里，因为教程写的是「直接用 XG-040G-MD 的固件」。它比 MD 多一块 MT7916 与第二个 USB，MD 固件用不上；装着 pbs05 的 ZN515 U-Boot 时，他的恢复页会以「does not match this board」拒收 MD 固件。待定：README 是否改成「ZN515XG-D（用 XG-040G-MD 固件）」
- [ ] 是否告诉 pbs05：PonWrt 内核缺 W29N02KVSIAF 的完整 ID，按 64 字节 OOB 算成 ECC4/spare 16，读不了他 U-Boot 按 spare 28 写的页，在 SIAF 板上起不来——待定

## 四、1.0.1 审查遗留

### 低

- [ ] ATF 补丁 100 有三颗芯片（MT29F02G08ABAGA、MT29F08G08ABACA、TC58NVG4S0HTA20）的控制器 ECC 写成 12，U-Boot 与 Linux 按芯片要求选 8。12 与 pbs05 的 `tf-a/.../parallel_nand_flash_table.c` 逐字一致，他的 U-Boot 同样选 8，所以他那边也不一致；这张表对 W29N02KVSIAF 写的是 4、原厂实为 8，不能当原厂依据。目前没有板子用这三颗；有了先看原厂引导打印的 ECC，再让三级统一
  - 2026-09-25 复审（`dffdead4ad`..`8fb7aa6ee9`）再次确认：U-Boot 补丁 123 没有这三颗的完整 ID，退回 ONFI 声明的强度，`airoha_nfc_calc_ecc_strength()` 取不低于它的最小一档即 8，按 ECC8 写 fip 卷；BL2 按 ECC12 读，这类板子第一次迁移后就起不来。修法二选一：ATF 补丁 100 的表改成 8，或在 U-Boot 补丁 123（Linux 补丁 904 同步）补上 ECC12 的完整 ID

## 五、已写好、没上真机

- `dffdead4ad`：页面忙时误判、红条按部分记账、DHCP 客户端模式保存地址
- ZN504XG-D 的 `factory` 卷（`dffdead4ad`）：首次开机建卷；写回 `reservearea.bin` 后重启，串口应有 `MAC fc:d5:86:3f:ce:00 from factory volume` 这类行
- HG5382A 的 `factory` 卷（`dffdead4ad`）：MAC 读 `0x2000`
- 出厂卷长度：`/dump?vol=` 导出截到规定长度（Nokia `ri`、`bosa` 为 256 KiB），写入时超出部分全 `0xff` 照收；已装机器上写不存在的出厂卷，空间不够时在上传前拒收
- TCP 发送窗口补丁 204；DHCP 开机拔插一次端口、REQUEST 回 NAK
- 第一节的并口 NAND 备份与刷回原厂；带 ECC 读页时 `dma_unmap` 改为等全部扇区 DECDONE 之后
- 补丁 204：被动建连时清掉对端 SYN 里的窗口缩放（SYN-ACK 不带，按 RFC 7323 两边都不缩放），SYN 自己的窗口不缩放；快速重传时 `tx()` 失败照首发一样复位连接。tcpsim 新增第 5 项（8 KiB 小窗口、应用慢读、带或不带 wscale、丢包、乱序），修前的 204 在这组里掉到约 4 KiB/s、上千段发到窗口外，修后为 0；第 4 项没取到速率时不再误判通过
- `/dump` 换窗口时往回留 64 KiB 重叠，窗口边上丢的段重传不再把前后两个窗口来回重读；校验和只折叠没算过的部分
- 系统诊断的串口输出只打英文汇总（不 OK 的按序号列出），i18ncheck 新增一条：函数收到中文参数后不许再把它打到串口
- BL33 大小检查：BL2 只检查压缩包（缓冲区 0x58000 / pnand 0x80000，减去约 16 KiB 解码器状态），解压后大小它不管（`lzmaBuffToBuffDecompress()` 不看传进去的上限）；`BL33_MAX` 改为 U-Boot 自己的界限 0x1f0000（TEXT_BASE + 2 MiB 以下留 64 KiB 给早期栈与 malloc），补丁 102 去掉不起作用的 `BL33_LIMIT` 放大，`check-bl33.sh` 另查 LZMA 的 lc+lp
- 换 U-Boot 后清环境变量：只写进教程 2.4（没勾「重建 UBI」、从 pbs05 换过来的，写完先在「U-Boot 环境变量」里「恢复默认」再重启）
- `scripts/find-reservearea.py`：按内容（第 10 块 `0x1010` 的型号与 MAC、第 14 块 `0x400` 的光模块校准页）从整片备份里找出 ZN504XG-D 的 `reservearea` 并导出 0x240000 字节，能跳过插进来的坏块；手上这份备份里已被擦掉（见第〇节），只用合成数据验证过
- HG5382A 的 dts 注释改为 Winbond `ef:da`
- 补丁 207：`airoha_eth_send()` 等描述符完成从 100 µs 放宽到 10 ms。原来超时返回却不挪 head，下一帧会改写 QDMA 可能还在读的描述符
- `wr_printf()` 日志满时整行丢弃、之后不再写入，不再留半行
- 教程线上版要跑 `publish-pages.sh` 才更新
- 1.0.1 复审修正（immortalwrt `dffdead4ad`）：重建 UBI 后当场建 env 卷并保存原厂格式——建卷时临时把 `ubi_format` 换成 echo，免得 `|| run ubi_format` 在 BL2 已写、fip 未写时擦 UBI 并重启；保存前把默认环境里有的变量恢复成默认值（带回调的如 `ipaddr` 不动，页面设的保留），否则会把原厂开机时 `web_uboot_no_ubi` 改掉的 `bootmenu_0` 存下去，以后每次开机直奔恢复页、`_firstboot` 不再跑；已存过格式的机器再重建 UBI 也照样保存。上传或 `/stock` 刷回进行中，拒绝 `/envreset`、`/bootonce`、`/netmode`、`/reboot`、`/boot`、`/wipecfg`、`/dhcpgw`、`/sfmt` 与 `/dump`，`/info` 回 503 不再重挂 UBI。「自动识别」找到多组、找到与已记录相同的一组、或已记录的是 dd 核对过的，都保留原记录。补丁 204 的 `TCP_SND_WND_SIZE` 注释更新
  - 真机：原厂 HG5382A 首次迁移勾「重建 UBI」，串口有 `stock flash format saved`；重启后进的是「Initialize environment」而不是恢复页，`factory` 卷建出来，`fw_printenv web_uboot_stock_nand` 有值；已迁移的机器再重建一次 UBI，重启后该变量仍在
- 恢复页换成液态玻璃主题（immortalwrt `dffdead4ad`）：只改 `page.html` 的 CSS，HTML 与脚本不动
  - 真机：刷 SPI NAND 板子（XG-040G-MF 余量最紧）能正常进恢复页；电脑上 Chrome、Edge、Safari、Firefox 各开一次，浅色深色都看，毛玻璃卡片上的橙色、红色警告字要看得清；上传大固件时页面不卡
  - 编进 U-Boot 的页面去掉 CSS 注释（`dffdead4ad`，`page.html` 源码照留）。CI 实测：XG-040G-MF 余 3539 B、ZN504XG-D 4767 B、XG-040G-TF 4589 B、XG-040G-MD 4322 B、HG5382A 约 98 KiB（CI 的 xz 比 OpenWrt 的大 1% 左右，真编余量略多）
  - 深浅色跟随系统（`dffdead4ad`）：没手动选过按系统，开着时系统切换也跟；切回与系统相同的一边即回到跟随。真机：系统深色时首次打开是深色；浏览器禁用网站数据时，英文浏览器仍显示英文
  - 复审修正（并进 `dffdead4ad`）：焦点框改用 outline（主按钮、危险按钮、侧栏当前项原来被自己的 box-shadow 盖掉）；侧栏描边改用内阴影，矮窗口下滚动不再跟着内容走。真机：电脑上按 Tab 走一遍，每个按钮都有蓝框
  - 不做：灵动岛式状态提示、完成时的圆环进度、分段控件滑块动画；手机体验不单独考虑（约 95% 用户用电脑）
  - `dffdead4ad`：原厂格式参数框默认收起（识别不出、参数不成立时自动展开）；「用 dd 备份核对」改成「自动识别」旁的按钮，选完文件直接核对；去掉「未选择文件」等占位字；刷回原厂说明压成两句。真机（HG5382A）：原厂格式页与刷回原厂选「不带 OOB」时参数都收起成一行；点「用 dd 备份核对」选原厂 dd 备份，结果出在按钮那行；刷回原厂页 1080p 下不用翻就看得到「刷写」
  - 复审修正（并进 `dffdead4ad`）：自动展开每种情形只开一次（识别不出与参数不成立同时在时不再来回弹）；自动识别、dd 核对、试读、保存一个在跑其余都灰掉。真机：dd 核对进行中其余三个按钮是灰的，完了恢复

## 六、计划

- 原厂系统里一键安装的工具：选机型 → 按步骤经原厂后台开 telnet、su → 传入并起服务 → 页面列出要备份的分区 → 写 BL2 + U-Boot。可参考 pbs05/an758x-stock2ubi（GPL-2.0；加载内核模块把 MTD 设为可写，经原厂驱动的 ECC 写 BL2 与只含 fip 的最小 UBI）。先做 SPI NAND 机型；HG5382A 要先确认原厂内核的 ECC（原厂引导是 ECC8），是 8 就得软件算 ECC4、按原始页写。工具稳定后再把恢复页的原厂格式识别精简成板级固定参数
- 「开机写保护、UBI 看出是自己的才放开写」的做法改动面太大，已归档在 immortalwrt 本地分支 `archive/flash-readonly`（`c33026d412`，未推送），主线改用 `dffdead4ad`、`dffdead4ad`


## 七、把 `master-airoha` 跟到当前上游（2026-12-09，分支已推到自建 Gitea，GitHub 上的 fork 没动）

`upstream.lock` 的基线是 2026-09-04 的 `a6215104b8`，但源码树真正的合并基点是 `b80b090e8e`（2026-09-23）；到 2026-12-08，immortalwrt `master` 比它多 2411 个提交。我们自己的提交只有 11 个（U-Boot、MD/MF/TF/ZN504/HG5382A 机型、cpufreq 散热、`nf_conntrack_max`）。

分支 `rebase-upstream-20261209`（`git.sangtm.dev/kurobirds/immortalwrt`）已把这 11 个提交 rebase 到上游 master（2026-12-08，`aea2f22457`）之上，另加两个提交：删除 `120`/`121`，以及从 `main-airoha-1.2.0` 摘过来的「网页 U-Boot 版本号改为 1.2.0」（不摘的话版本会退回 1.1.0）。

注意 Gitea 上还有一条更新的线 `main-airoha-1.2.0`（基点 `2f97ee0c9f`，2026-10-17，比上面的上游旧 1387 个提交）。两条线的改动逐文件比对：1.2.0 改了 96 个文件、本分支改了 94 个，**只差 `120`/`121`**，其余要么内容相同（82 个），要么只差上游在 10~12 月间自己改过的部分（12 个，合并时无冲突）。合并时以 `main-airoha-1.2.0` 为准，别再基于 `master-airoha`（停在 1.1.0）。

冲突只有三处，都是设备清单合并：

- `arm-trusted-firmware-airoha/Makefile` 的 `BUILD_DEVICES`：上游把 EVB 名字换了，保留上游清单，再追加 `nokia_xg-040g-tf-ubi`、`znxt_zn504xg-d-ubi`、`fiberhome_hg5382a-ubi`
- `uboot-envtools/files/airoha_an7581`：上游清单 + `nokia,xg-040g-tf-ubi`
- `airoha/an7581/base-files/lib/upgrade/platform.sh`：上游已处理 `nokia,xg-040g-md)`，只追加 `fiberhome,hg5382a`

要点：

- [ ] 上游 `112-mtd-spinand-fmsh-add-support-for-FM25G0xB` 与本分支的 `120`/`121` 是同一批 Linux 提交。对 U-Boot v2026.07 的 `fmsh.c` 实测：先打 112 再打 120，120 有 1/3 个 hunk 失败，121 被判为已应用。所以已删 `120`/`121`，复旦微支持改由上游提供
- [ ] 上游已含内核补丁 `185`~`192`（`188` 修共享 QDMA TX 环的 BQL 下溢，对 SQM 有影响）、`193-xx`、`194`（LRO offload，取代本分支的 `916-02` HW GRO）；`920-12` 并入 `193-03`，`920-16` 与 `160` 删除。真机重点看 `rx-gro-list` 在新 LRO 下的行为
- [x] U-Boot 补丁栈已验证：对 `u-boot-2026.07`（sha256 与 `PKG_HASH` 一致）先拷 `src/`、再按顺序打 `patches/` 全部 56 个，全部干净落位，没有 fuzz、没有 `.rej`
- [ ] 内核补丁栈整体能否打上还没验证（`902`~`904` 与其它 airoha 补丁没有重叠，风险低）。验证办法：Run workflow，`repo_url` 填 `https://git.sangtm.dev/kurobirds/immortalwrt.git`、`repo_branch` 填 `rebase-upstream-20261209`、`release` 选 `artifact`（非默认仓库编出来的固件一律只传 Artifact，不会发 Release 或更新选包索引）
- [ ] 真机通过后再更新 `upstream.lock`（`UPSTREAM_COMMIT`/`UPSTREAM_DATE`，必要时 `UBOOT_AIROHA_VERSION`）
- [ ] 真机：HG5382A 的 `gsw_phy2~4` 我们写了 `interrupts`（依赖补丁 `131`），pbs05 没写——确认拔插网线时链路状态能及时更新
- [ ] `airoha_en7581_npu` 固件：上游多了 `airoha-en7581-mt7996-npu-firmware`，只有带 MT7996 无线卡的板子才需要，ONT 暂不用
- [ ] 桥接模式 / IPTV / VLAN 的硬件转发需要 rchen14b 的 `nft_flow_offload` 桥接补丁与 PPE L2B 修正，本分支没有；路由 NAT 不受影响。**先别带**：社区实测这条路不稳，见下面第八节

## 八、社区新发现（2026-12-09 复查，均待真机验证）

来源：pbs05/ponwrt 的 issue 与 PR、恩山论坛、netdev 邮件列表、Ljzd-PRO/xg040g-openwrt-switch。

- [ ] **（已加默认值，待真机对比）** `sqm-scripts-airoha` 现在首次开机会把 `flow_offloading_hw` 关掉（`95-sqm-airoha-hw-offload`，只改还是 `1` 的）。真机要对比：关/开硬件分载下，XG-040G-MD 与 HG5382A 的 LAN1~LAN4 → WAN 吞吐、满速时的 CPU 占用；确认 LAN2/LAN3 限速是否随之消失。得失不划算就把这个脚本从包里去掉
- [ ] **LAN2/LAN3 对外限速**：开硬件分载后 HG5382A 的 LAN2/LAN3 只有 300 Mbit/s 左右，LAN1/LAN4 正常（[ponwrt#137](https://github.com/pbs05/ponwrt/issues/137)）；恩山 thread-8492416 里 XG-040G-MD、ZN504XG-D、HG5585F 都有同样现象，LAN2/LAN3 内网互访满速、只是对 PON 侧只有 230~250 Mbit/s。**本项目受影响的可能性高**：firewall4 补丁 `001-firewall4-add-support-for-fullcone-nat` 把 `flow_offloading`、`flow_offloading_hw` 默认都设成 1。真机验证：iperf3 分别从 LAN2、LAN4 打到 WAN 侧，再关 `flow_offloading_hw` 重测；LuCI「Airoha SoC Status」页的 CDM `rx_hwf_drop` 是否随之增长，可用来判断是不是 PPE 拥塞丢包
- [ ] 16K SRAM 拥塞门限没有初始化（[ponwrt#63](https://github.com/pbs05/ponwrt/issues/63)）：硬件分载下 2.5G 口往千兆口的突发会提前丢包，作者按 SDK 的 LAN/WAN 两套常数给了初始化方案（实测 15 秒内 19840/669696 个包丢失，补完后九组 UDP 共 26487697 个包不丢）。可能与上一条有关，但没有证据，别当结论。先观察上游 `airoha_eth` 是否合入
- [ ] 上游 net-next 里还有两个没进 OpenWrt 的新特性：XDP 支持（2026-09-20 的补丁，合入后 dae / AF_XDP 可受益）；LRO 已在上游 `194`。合入后再评估
- [ ] 桥接硬件转发**不可靠，先别带 `999-*` 桥接补丁**：ponwrt 的桥接是软桥，XG-040G-MD 桥接只有 1300 Mbit/s 左右、原厂是 2400（恩山 thread-8494923，[ponwrt#143](https://github.com/pbs05/ponwrt/issues/143)）；Ljzd-PRO/xg040g-openwrt-switch 实测 PPE 二层转发规则能显示 `in_hw`，但 DSA 到 `eth1` 会稳定丢包，所以公共固件直接锁死 NPU 关闭。等有人在 MD 上验证通过再说
- [ ] `tc htb offload` 在 `eth0` 上被接受却不限速（[ponwrt#142](https://github.com/pbs05/ponwrt/issues/142)）：SQM 用软件整形即可，不要用 offload
- [ ] 没有 AES 指令：恩山 thread-8463300、猫点饭实测 ZN504XG-D 的 TLS `aes-128-gcm` 跑 100 Mbit/s 时 CPU 已到 74%，所以代理协议选 chacha20-poly1305，EIP93 对代理流量反而更慢，保持关闭
- [ ] [ponwrt#140](https://github.com/pbs05/ponwrt/pull/140)（WED TX / 98K NPU RX、站点间 PPE 直转、QDMA0 硬件 WRED）只对带 MT7915/MT7916 无线的板子有用，光猫类机型不适用
- [x] `kmod-leds-gpio`：ponwrt#141 报的缺包问题，本项目 5 个配置和 fork 的 `DEVICE_PACKAGES` 都已包含，不受影响