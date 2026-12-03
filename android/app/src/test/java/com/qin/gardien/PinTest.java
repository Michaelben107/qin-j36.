package com.qin.gardien;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotEquals;
import static org.junit.Assert.assertTrue;

import java.util.Arrays;
import java.util.Collections;

import org.junit.Test;

public class PinTest {

    @Test
    public void validPins() {
        for (String p : new String[]{"1234", "000000", "123456789012"}) assertTrue(p, Pin.isValid(p));
    }

    @Test
    public void invalidPins() {
        for (String p : new String[]{null, "", "123", "1234567890123", "12a4", "12 34", "1234\n",
                "１２３４", "١٢٣٤", "-1234"}) {
            assertFalse(String.valueOf(p), Pin.isValid(p));
        }
    }

    @Test
    public void hashIsSaltedAndStable() {
        String s1 = Pin.newSalt(), s2 = Pin.newSalt();
        assertNotEquals(s1, s2);
        assertEquals(Pin.hash(s1, "1234"), Pin.hash(s1, "1234"));
        assertNotEquals(Pin.hash(s1, "1234"), Pin.hash(s2, "1234"));
        assertNotEquals(Pin.hash(s1, "1234"), Pin.hash(s1, "1235"));
    }

    @Test
    public void matches() {
        String s = Pin.newSalt();
        String h = Pin.hash(s, "8642");
        assertTrue(Pin.matches(s, h, "8642"));
        assertFalse(Pin.matches(s, h, "8643"));
        assertFalse(Pin.matches(s, h, ""));
        assertFalse(Pin.matches(s, h, null));
        assertFalse(Pin.matches(null, h, "8642"));
        assertFalse(Pin.matches(s, null, "8642"));
    }

    @Test
    public void packagesParsing() {
        assertEquals(Arrays.asList("com.a", "com.b_c.d1"), Pin.packages(" com.a ,com.a,, com.b_c.d1 "));
        assertEquals(Collections.emptyList(), Pin.packages(null));
        assertEquals(Collections.emptyList(), Pin.packages(""));
        assertEquals(Collections.singletonList("com.ok"),
                Pin.packages("com.ok,rm -rf,com,1com.a,com.a;reboot,$(id)"));
    }

    @Test
    public void lockoutAfterFiveFailures() {
        long now = 1_000_000L;
        int fails = 0;
        for (int i = 1; i < Pin.MAX_FAILS; i++) {
            long[] st = Pin.registerFailure(fails, now);
            assertArrayEquals(new long[]{i, 0}, st);
            fails = (int) st[0];
        }
        long[] st = Pin.registerFailure(fails, now);
        assertEquals(0, st[0]);
        assertEquals(now + Pin.BLOCK_MS, st[1]);
    }
}
