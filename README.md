# MCFPP Community Libraries

给 Minecraft Java 版 26.3 的原版函数库提供 MCFPP 接口。每个库可以独立安装。示例使用 MCFPP 0.2.0。

| 原版项目 | 原作者 | MCFPP 命名空间 | 上游许可 |
| --- | --- | --- | --- |
| [Bookshelf 4.2.1](https://github.com/mcbookshelf/bookshelf/tree/v4.2.1) | Gunivers 和 Bookshelf 贡献者 | `io.github.mcbookshelf` | MPL-2.0，含 [Lantern Load](https://github.com/LanternMC/load) 的 0BSD |
| [UUID Hex 1.4](https://github.com/CJDevZ/UUID-Hex) | CJDev | `io.github.cjdevz` | MIT |
| [D Better Schedule 1.4](https://github.com/Dahesor/D-Better-Schedule) | Dahesor | `io.github.dahesor` | MIT，内含的 `gu` 使用 Unlicense |

原作者保有各自作品的署名。本仓库的贡献者负责 MCFPP 接口和制品打包。坐标按上游 GitHub 用户名和仓库名转换为小写，发布在 [MCFPP Nexus](https://nexus.mcfpp.top/)。

## 安装和使用

在 MCFPP 工程目录执行所需的命令。坐标中冒号前的部分就是 MCFPP 命名空间。请精确指定带 `-mcfpp.1` 的版本，后缀中的 1 表示该上游版本的第一次封装修订。

```sh
mcfpp add io.github.mcbookshelf:bookshelf@4.2.1-mcfpp.1
mcfpp add io.github.cjdevz:uuid-hex@1.4.0-mcfpp.1
mcfpp add io.github.dahesor:d-better-schedule@1.4.0-mcfpp.1
```

已安装首发版的工程需要同步更新依赖和源码中的 `import`。安装三个库后可以这样导入，按需保留对应行。

```mcfpp
import io.github.mcbookshelf:*
import io.github.cjdevz:*
import io.github.dahesor:*
```

例如，安装 Bookshelf 后可以直接在 MCFPP 中调用最大公因数函数。

```mcfpp
import mcfpp.lang:*
import io.github.mcbookshelf:*

@Run
func main() {
    var value = gcd(84, 30)
    nbtStorageRef<int>("demo:result", "gcd").set(value)
}
```

[完整示例](examples/demo/src/main.mcfpp) 包含三个库的调用和一个延迟回调。在本仓库根目录执行 `mcfpp build --project examples/demo`，将 `examples/demo/build/community/` 放入世界的 `datapacks/`。在游戏中执行以下命令。

```mcfunction
/reload
/function demo:main
/data get storage demo:result
```

`gcd` 应为 6，`hex` 应为 `"#123456"`，`upper` 应为 `"MCFPP"`，`die` 介于 1 和 6 之间。5 游戏刻后，`ready` 和 `callback` 应当都变成 1。以玩家身份执行 `/function demo:entity_info` 和 `/function demo:player_info` 查看 UUID 与经验数据。

## 接口

### [Bookshelf](bookshelf/src)

| 调用 | 返回值与约定 |
| --- | --- |
| `gcd(a, b)`、`isqrt(n)` | 非负整数最大公因数、向下取整的平方根。负数输入返回 0 |
| `ipow(x, y)`、`factorial(n)` | 整数幂和阶乘。指数超出 0 到 31 或阶乘参数超出 0 到 12 时返回 0 |
| `bitCount(n)`、`bitLength(n)` | 置位数与位长 |
| `bitAnd(a, b)`、`bitOr(a, b)`、`bitXor(a, b)`、`bitNot(n)` | 按位与、或、异或、取反 |
| `rgb(red, green, blue)`、`colorHex(color)` | 24 位 RGB 整数和带 # 的十六进制字符串。无效通道返回 -1，无效颜色返回空串 |
| `randomInt(low, high)` | 闭区间随机整数。范围相等或倒置时返回 low |
| `upperCase(input)`、`lowerCase(input)`、`reverseString(input)` | 字符串大小写转换和反转，字符覆盖范围由上游决定 |
| `totalXp()`、`xpForLevel()`、`xpToNextLevel()` | 玩家总经验、当前等级升一级所需经验和剩余需求。无玩家执行者时返回 0 |

MCFPP 模块包含 `bs.math`、`bs.color`、`bs.bitwise`、`bs.string`、`bs.random`、`bs.xp` 和依赖 `bs.log`。整数使用原版 32 位记分板。原版模块强加载包含 `-30000000 1600` 的区块，在那里放置辅助实体，并在 `-30000000 0 1605` 和 `-30000000 0 1606` 放置循环命令方块和饰纹陶罐。

### [UUID Hex](uuidhex/src)

`executorUuid()` 读取当前实体的 UUID。`uuidFromInts(a, b, c, d)` 按 NBT 的 `[I;a,b,c,d]` 顺序转换四个有符号整数。两者使用执行者记分板，返回带连字符的字符串，无实体执行者时返回空串。

### [D Better Schedule](schedule/src)

| 调用 | 行为 |
| --- | --- |
| `afterTicks(ticks, command)` | 延迟执行命令。执行者失效时丢弃 |
| `afterFunction(ticks, id)` | 延迟调用完整原版函数 ID。MCFPP 回调见[示例中的 entrypoints](examples/demo/mcfpp.toml) |
| `afterLoginDelay(ticks, command)` | 以玩家身份调用，离线期间到期的任务等上线后执行 |
| `afterOnlineTicks(ticks, command)` | 以玩家身份调用，只计算在线时间 |
| `scheduleCommand(ticks, command, policy)` | 指定 `discard`、`by_server`、`delay` 或 `pause` |

时间单位为游戏刻，非正数跳过。命令省略开头的斜杠。延迟回调通过导出的入口运行，调用帧内的局部变量不会自动传递。

## 来源和分发

[MIT](LICENSE) 适用于本仓库编写的 MCFPP 封装、示例和脚本。上游文件保留各自许可。每个版本的 Maven 制品包含 POM、Mcfpm 描述符和两种 ZIP。

- `datapack` 提供原版数据包，含上游文件、许可和打包说明。Bookshelf 使用完整套件。
- `mcfpp` 提供预编译库和运行资源。各模块的加载与 tick 标签经 MCFPP 生命周期函数合并，许可和说明位于 `data/io.github.<上游账号>/licenses/`。使用封装时只加载一份上游资源。

[上游锁定清单](upstream.json) 记录下载地址和 SHA-256。Bookshelf 的共享加载器文件去重，合并后的两个模块发现标签及其他改动过的 Bookshelf 文件继续使用 MPL-2.0。UUID Hex 的封装只采用现代单数目录。D Better Schedule 随附 `gu` 的许可。

## 构建与维护

准备 JDK 25、Python 3.11+ 和 MCFPP 0.2.0 完整 JAR，在仓库根目录运行以下命令。首次构建下载并校验上游文件，再次构建可以加 `--offline`。仅构建某一个库时使用 `--only bookshelf` 等参数。

```sh
python scripts/build.py --jar /path/to/MCFPP-0.2.0.jar
python scripts/verify.py --jar /path/to/MCFPP-0.2.0.jar --add
```

构建使用临时目录为每个项目装配 `upstream/`。验证脚本使用独立缓存和 `build/repository/` 中的本地 Maven 仓库逐个安装三个库，再锁定依赖离线编译。添加 `--remote` 可验证线上制品。

版本来自各自的 `mcfpp.toml`，Git 标签格式为 `bookshelf/v4.2.1-mcfpp.1`、`uuidhex/v1.4.0-mcfpp.1`、`schedule/v1.4.0-mcfpp.1`。维护者可用环境变量 `NEXUS_USERNAME` 和 `NEXUS_PASSWORD` 运行 `python scripts/publish.py bookshelf` 核对制品。加 `--publish` 才上传缺失的版本。已有版本逐文件校验，遇到冲突或不完整的版本时停止。
