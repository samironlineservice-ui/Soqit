package uz.soqit.app.api;

public final class Endpoints {

    private Endpoints() {}

    // Auth
    public static final String LOGIN      = "/api/login";
    public static final String REGISTER   = "/api/register";
    public static final String SEND_OTP   = "/api/send-otp";
    public static final String VERIFY_OTP = "/api/verify-otp";
    public static final String PASSWORD_RESET = "/api/password/reset";

    // User
    public static String user(long uid)              { return "/api/user/" + uid; }
    public static final String PROFILE_UPDATE        = "/api/profile/update";

    // Items
    public static final String ITEMS                 = "/api/items";
    public static String item(long iid)              { return "/api/items/" + iid; }
    public static String userItems(long uid)         { return "/api/items/user/" + uid; }

    // Messages
    public static final String SEND_MESSAGE          = "/api/messages/send";
    public static final String CONVERSATION          = "/api/messages/conversation";
    public static String chats(long uid)             { return "/api/messages/chats/" + uid; }
    public static String unread(long uid)            { return "/api/messages/unread/" + uid; }

    // Misc
    public static final String REQUESTS              = "/api/requests";
    public static final String SETTINGS              = "/api/settings";
    public static final String STATS                 = "/api/stats";

    // Notifications
    public static final String NOTIF_LIST            = "/api/notifications/list";
    public static final String NOTIF_UNREAD          = "/api/notifications/unread";
    public static final String NOTIF_READ_ALL        = "/api/notifications/read-all";
    public static String notifRead(long nid)         { return "/api/notifications/read/" + nid; }

    // UGC: report + block
    public static final String REPORT                = "/api/report";
    public static final String BLOCK                 = "/api/block";
    public static final String UNBLOCK               = "/api/unblock";
    public static final String BLOCKED_USERS         = "/api/blocked-users";
}
