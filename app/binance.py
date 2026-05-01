import asyncio
import websockets
import json
import logging
import ssl
import os
import aiohttp
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class BinanceWSTest:
    def __init__(self, proxy_url="http://127.0.0.1:7897"):
        self.proxy_url = proxy_url
        self.base_url = "wss://stream.binance.com:9443"

    async def test_rest_api(self):
        """先测试REST API是否通过代理可达"""
        logger.info("🔍 测试REST API连接...")
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                        "https://api.binance.com/api/v3/ping",
                        proxy=self.proxy_url,
                        timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        logger.info("✅ REST API 可达！")
                        return True
                    else:
                        logger.warning(f"⚠️  REST API 返回状态码: {resp.status}")
        except Exception as e:
            logger.error(f"❌ REST API 不可达: {e}")
        return False

    async def test_single_stream(self, stream_name="btcusdt@trade"):
        """测试单个Stream连接"""
        url = f"{self.base_url}/ws/{stream_name}"
        logger.info(f"📡 连接: {url}")
        logger.info(f"🔌 使用代理: {self.proxy_url}")

        # 设置环境变量代理
        os.environ['HTTP_PROXY'] = self.proxy_url
        os.environ['HTTPS_PROXY'] = self.proxy_url

        try:
            async with websockets.connect(
                    url,
                    open_timeout=15,
                    ping_interval=None,
                    ssl=ssl._create_unverified_context()
            ) as ws:
                logger.info("✅ WebSocket 连接成功！")

                # 接收数据
                for i in range(5):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=15)
                        data = json.loads(msg)

                        # 格式化输出
                        if 'e' in data:
                            event_type = data['e']
                            if event_type == 'trade':
                                price = float(data['p'])
                                qty = float(data['q'])
                                trade_time = datetime.fromtimestamp(data['T'] / 1000).strftime('%H:%M:%S')
                                logger.info(f"  💰 交易 #{i + 1}: {price:.2f} | 量: {qty:.5f} | {trade_time}")
                            else:
                                logger.info(f"  📊 {event_type}: {json.dumps(data, indent=2)[:200]}")
                        else:
                            logger.info(f"  📨 消息 #{i + 1}: {json.dumps(data, indent=2)[:200]}")

                    except asyncio.TimeoutError:
                        logger.warning("  ⚠️  接收超时")
                        break

                return True

        except Exception as e:
            logger.error(f"❌ WebSocket连接失败: {e}")
            return False
        finally:
            del os.environ['HTTP_PROXY']
            del os.environ['HTTPS_PROXY']

    async def test_combined_streams(self):
        """测试组合Stream"""
        streams = ["btcusdt@trade", "btcusdt@kline_1m"]
        stream_param = "/".join(streams)
        url = f"{self.base_url}/stream?streams={stream_param}"

        logger.info(f"📡 连接组合流: {streams}")

        os.environ['HTTP_PROXY'] = self.proxy_url
        os.environ['HTTPS_PROXY'] = self.proxy_url

        try:
            async with websockets.connect(
                    url,
                    open_timeout=15,
                    ssl=ssl._create_unverified_context()
            ) as ws:
                logger.info("✅ 组合流连接成功！")

                for i in range(5):
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=15)
                        data = json.loads(msg)
                        stream = data.get('stream', 'unknown')
                        logger.info(f"  📊 [{stream}] 消息 #{i + 1}")
                    except asyncio.TimeoutError:
                        break

        except Exception as e:
            logger.error(f"❌ 组合流失败: {e}")
        finally:
            del os.environ['HTTP_PROXY']
            del os.environ['HTTPS_PROXY']

    async def start_price_monitor(self):
        """启动价格监控（持续运行）"""
        url = f"{self.base_url}/ws/btcusdt@trade"

        os.environ['HTTP_PROXY'] = self.proxy_url
        os.environ['HTTPS_PROXY'] = self.proxy_url

        print(f"\n🚀 启动 BTC/USDT 实时价格监控...")
        print(f"📡 连接到: {url}")
        print(f"🔌 使用代理: {self.proxy_url}")
        print("按 Ctrl+C 停止\n")

        try:
            async with websockets.connect(
                    url,
                    open_timeout=15,
                    ping_interval=20,
                    ping_timeout=10,
                    ssl=ssl._create_unverified_context()
            ) as ws:
                print("✅ 连接成功！开始接收数据...\n")

                while True:
                    msg = await ws.recv()
                    data = json.loads(msg)

                    if data.get('e') == 'trade':
                        price = float(data['p'])
                        qty = float(data['q'])
                        timestamp = datetime.fromtimestamp(data['T'] / 1000)
                        is_buyer_maker = data['m']
                        direction = "🔴 卖" if is_buyer_maker else "🟢 买"

                        print(f"{timestamp.strftime('%H:%M:%S')} {direction} | "
                              f"价格: ${price:,.2f} | 量: {qty:,.5f} BTC")

        except KeyboardInterrupt:
            print("\n⏹️  监控已停止")
        except Exception as e:
            logger.error(f"连接错误: {e}")
        finally:
            del os.environ['HTTP_PROXY']
            del os.environ['HTTPS_PROXY']


async def main():
    tester = BinanceWSTest(proxy_url="http://127.0.0.1:7897")

    print("\n" + "=" * 60)
    print("🔗 币安 WebSocket 连接测试 (代理: 127.0.0.1:7897)")
    print("=" * 60)

    # 1. 测试REST API
    rest_ok = await tester.test_rest_api()

    if not rest_ok:
        print("\n❌ REST API 无法访问，请检查代理设置")
        return

    # 2. 测试WebSocket
    print("\n" + "-" * 60)
    ws_ok = await tester.test_single_stream()

    if ws_ok:
        # 3. 测试组合流
        print("\n" + "-" * 60)
        await tester.test_combined_streams()

        # 4. 启动实时监控
        print("\n" + "-" * 60)
        choice = input("是否启动实时价格监控？(y/n): ").strip().lower()
        if choice == 'y':
            await tester.start_price_monitor()
    else:
        print("\n💡 WebSocket 连接失败。可能的解决方案：")
        print("  1. 检查代理是否支持 WebSocket 连接")
        print("  2. 尝试其他端口: 7890, 10809, 1080")
        print("  3. 使用命令行参数: --proxy=http://127.0.0.1:XXXX")


if __name__ == "__main__":
    import sys

    # 支持命令行指定代理
    proxy_url = "http://127.0.0.1:7897"
    for arg in sys.argv:
        if arg.startswith('--proxy='):
            proxy_url = arg.split('=')[1]

    tester = BinanceWSTest(proxy_url=proxy_url)
    asyncio.run(main())