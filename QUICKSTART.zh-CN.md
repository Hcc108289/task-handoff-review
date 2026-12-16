# Task Handoff Review 中文快速开始

## 浏览器里先走一次接力

用 Python 3.12 或 3.13，从可信的源码解压目录运行：

```sh
python -B examples/demo.py HARMONY_DEMO
```

打开新目录里的 `00-start.html`。先看最后可核对的记录、目前谁决定、**未知**的材料，再点「核对接力」。可以先预览学生版，确认改方向，或者取消。可撤销回教师方向；旧学生路径仍能查。Tab 选择控件，Enter 或空格触发；在预览区按 Escape 可以取消。页面没有后端或账本写入：只是让你操作演练状态、对照真实本地 CLI 走过的合成回执。不开脚本时，报告仍可看，终端仍可用。

## 实际改方向，在终端

先在可信源码目录构建并安装：

```sh
python -B tools/portable.py build . Harmony.pyz
python -B tools/portable.py install Harmony.pyz TRUSTED_SHA256 NEW_INSTALL_DIR
```

用可信本地构建刚输出的摘要替换 `TRUSTED_SHA256`。然后换到**所有 Git 仓库之外的私有目录**。真实课稿、快照、回执和两种受众材料放在那里，不要与发布源码或安装文件混在一起。把下面的路径与项目名换成你的实际值，有空格则保留引号。

```sh
python -B "/absolute/new-install-dir/Harmony.pyz" init goal.json MY_WORKSPACE
python -B "/absolute/new-install-dir/Harmony.pyz" console MY_WORKSPACE paper-coast
```

菜单对应实际工作区操作：1 保存待核文件、2 用确切 SHA 核对、3 只预览、4 用预览的确切 SHA 应用、5 撤回草案、6 用当前事件序号确认恢复旧方向、7 记录中断、8 复验后接上、9 另存已确认文件、0 离开。老师限定文件和全部历史没有出现在共享报告的链接里。操作只由你在终端主动触发；网页没有授权效力。恢复账本不等于确认未审核文件。

也可直接运行命令。在看过草案的保留／重做列表之后，才执行下一行。把 `DRAFT_SHA256`、`OLD_REVISION` 和 `CURRENT_EVENT` 分别换成已阅读草案的摘要、要恢复的原修订号和**当前**记录的事件序号：

```sh
python -B "/absolute/new-install-dir/Harmony.pyz" status MY_WORKSPACE paper-coast
python -B "/absolute/new-install-dir/Harmony.pyz" propose MY_WORKSPACE paper-coast student-goal.json NEW_DRAFT
python -B "/absolute/new-install-dir/Harmony.pyz" apply MY_WORKSPACE paper-coast NEW_DRAFT DRAFT_SHA256
python -B "/absolute/new-install-dir/Harmony.pyz" undo MY_WORKSPACE paper-coast OLD_REVISION --confirm-seq CURRENT_EVENT
```

对一个仍有效的草案，撤回用 `withdraw WS PROJECT DRAFT SHA256`。如果记录有其他变化，原草案可能过期；重新预览，不要复用旧摘要。恢复用 `freeze WS PROJECT NEW_PRIVATE_DIR`、`restore SNAPSHOT PROJECT NEW_WS` 新建独立目录。只取某个已确认结果用 `recover WS PROJECT REVISION TASK NEW_DIR`。没有“自动继续”或真正的费用估算；断线时用最后已确认的记录和未知状态，不用猜完成百分比。

应用新版本应另装专用目录；卸载从可信源码运行 `python -B tools/portable.py uninstall INSTALL_DIR TRUSTED_SHA256`。真实课稿、工作区、草案及快照继续放仓外私有。此次未有人试验真实接手体验，不据此声称更快或更少误触。
