import QtQuick 2.15

Rectangle {
    id: root
    width: 8
    height: 8
    radius: 4

    property color dotColor: "white"
    property int delay: 0

    color: dotColor

    SequentialAnimation on opacity {
        running: true
        loops: Animation.Infinite

        PauseAnimation { duration: root.delay }
        NumberAnimation { from: 0.3; to: 1.0; duration: 500 }
        NumberAnimation { from: 1.0; to: 0.3; duration: 500 }
    }
}
