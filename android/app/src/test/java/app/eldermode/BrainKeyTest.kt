package app.eldermode

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.net.InetAddress
import java.net.ServerSocket
import kotlin.concurrent.thread

/** BRAIN_KEY (30 Nov): the phone sends X-Brain-Key on every call to the Brain when a key is built in, and no
 *  header at all when it is empty (an open Brain, docker with no keys). */
class BrainKeyTest {
    private fun seenHeader(key: String): String? {
        var got: String? = null
        val srv = ServerSocket(0, 1, InetAddress.getByName("127.0.0.1"))
        val t = thread {
            srv.accept().use { s ->
                val r = s.getInputStream().bufferedReader()
                var len = 0
                while (true) {
                    val line = r.readLine() ?: break
                    if (line.isEmpty()) break
                    val (k, v) = line.split(":", limit = 2).let { if (it.size == 2) it[0].trim() to it[1].trim() else "" to "" }
                    if (k.equals("X-Brain-Key", true)) got = v
                    if (k.equals("Content-Length", true)) len = v.toInt()
                }
                repeat(len) { r.read() }
                s.getOutputStream().write("HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}".toByteArray())
            }
        }
        try {
            BrainClient({ "http://127.0.0.1:${srv.localPort}" }, { key }).ask("wifi", "maa", JSONObject(), null)
        } finally { t.join(5000); srv.close() }
        return got
    }

    @Test fun a_built_in_key_is_sent() = assertEquals("family-key-1", seenHeader("family-key-1"))
    @Test fun no_key_sends_no_header() = assertNull(seenHeader(""))
}

/** Codex round 1 (HIGH): the key never goes out over plain http, except to this phone or computer itself. */
class BrainKeyTransportTest {
    @Test fun https_and_loopback_may_carry_the_key() {
        org.junit.Assert.assertTrue(BrainClient.keyAllowed("https://lanes-server.example.net"))
        org.junit.Assert.assertTrue(BrainClient.keyAllowed("http://127.0.0.1:8787"))
        org.junit.Assert.assertTrue(BrainClient.keyAllowed("http://localhost:8787"))
    }
    @Test fun plain_http_elsewhere_may_not() {
        for (u in listOf("http://192.168.1.5:8787", "http://lanes-server.example.net", "HTTP://10.0.0.2", "http://127.0.0.1.evil.com"))
            org.junit.Assert.assertFalse(u, BrainClient.keyAllowed(u))
    }
}
